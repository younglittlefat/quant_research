//! Headroom for interactive applications on the workstation running the order worker.
use crate::error::{Error, Result};
use std::thread;

const GIB: u64 = 1 << 30;

#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct HostResources {
    pub total_ram_bytes: u64,
    pub avail_ram_bytes: u64,
    pub memory_load_pct: u32,
    pub logical_cpus: usize,
    pub cpu_busy_pct: Option<f64>,
}

pub(crate) struct Config {
    pub hard_max_workers: usize,
    min_free_ram_fraction: f64,
    min_free_ram_bytes: u64,
    max_memory_load_pct: u32,
    max_cpu_busy_pct: f64,
}

impl Default for Config {
    fn default() -> Self {
        Self { hard_max_workers: 4, min_free_ram_fraction: 0.25, min_free_ram_bytes: 8 * GIB,
               max_memory_load_pct: 85, max_cpu_busy_pct: 75.0 }
    }
}

#[derive(Debug, Clone, Copy)]
pub(crate) struct ResourceDecision {
    pub workers: usize,
    pub reason: &'static str,
    pub logical_cpus: usize,
    pub avail_ram_bytes: u64,
    pub reserve_ram_bytes: u64,
    pub memory_load_pct: u32,
    pub cpu_busy_pct: Option<f64>,
}

pub(crate) fn decide_workers(host: HostResources, count: usize, bytes_per_worker: u64, config: &Config) -> ResourceDecision {
    let reserve = ((host.total_ram_bytes as f64 * config.min_free_ram_fraction) as u64)
        .max(config.min_free_ram_bytes.min(host.total_ram_bytes / 2));
    let usable = host.avail_ram_bytes.saturating_sub(reserve);
    let (workers, reason) = if host.total_ram_bytes == 0 || host.avail_ram_bytes > host.total_ram_bytes
        || host.logical_cpus == 0 || host.memory_load_pct > 100
        || host.cpu_busy_pct.is_some_and(|p| !(0.0..=100.0).contains(&p)) {
        (1, "telemetry_unavailable_fallback_single")
    } else if host.memory_load_pct >= config.max_memory_load_pct {
        (1, "high_memory_load")
    } else if host.cpu_busy_pct.is_some_and(|p| p >= config.max_cpu_busy_pct) {
        (1, "high_cpu_busy")
    } else if bytes_per_worker == 0 || usable < bytes_per_worker {
        (1, "ram_reserve_clamped")
    } else {
        let cpu_cap = (host.logical_cpus / 4).max(1);
        let ram_cap = (usable / bytes_per_worker).saturating_add(1);
        let cap = count.max(1).min(config.hard_max_workers.clamp(1, 8)).min(cpu_cap)
            .min(usize::try_from(ram_cap).unwrap_or(usize::MAX));
        if host.cpu_busy_pct.is_some_and(|p| p >= 60.0) {
            (cap.min(2), "cpu_busy_throttled")
        } else {
            (cap, "within_headroom")
        }
    };
    ResourceDecision { workers, reason, logical_cpus: host.logical_cpus, avail_ram_bytes: host.avail_ram_bytes,
        reserve_ram_bytes: reserve, memory_load_pct: host.memory_load_pct, cpu_busy_pct: host.cpu_busy_pct }
}

#[cfg(windows)]
mod host {
    use super::*;
    use std::{ffi::c_void, mem::size_of, sync::Mutex, time::{Duration, Instant}};

    #[repr(C)]
    #[derive(Default)]
    struct MemoryStatus {
        length: u32, load: u32, total: u64, available: u64, total_page: u64,
        available_page: u64, total_virtual: u64, available_virtual: u64, extended: u64,
    }

    #[repr(C)]
    #[derive(Default)]
    struct FileTime { low: u32, high: u32 }
    impl FileTime {
        fn ticks(&self) -> u64 { (u64::from(self.high) << 32) | u64::from(self.low) }
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn GetCurrentProcess() -> *mut c_void;
        fn SetPriorityClass(process: *mut c_void, class: u32) -> i32;
        fn GlobalMemoryStatusEx(status: *mut MemoryStatus) -> i32;
        fn GetSystemTimes(idle: *mut FileTime, kernel: *mut FileTime, user: *mut FileTime) -> i32;
    }

    pub(crate) fn apply_background_priority() -> Result<bool> {
        if unsafe { SetPriorityClass(GetCurrentProcess(), 0x00004000) } == 0 {
            return Err(Error::bad("worker_priority_unavailable"));
        }
        Ok(true)
    }

    fn times() -> Option<(u64, u64)> {
        let (mut idle, mut kernel, mut user) = (FileTime::default(), FileTime::default(), FileTime::default());
        (unsafe { GetSystemTimes(&mut idle, &mut kernel, &mut user) } != 0)
            .then(|| (idle.ticks(), kernel.ticks() + user.ticks()))
    }

    fn cpu_busy() -> Option<f64> {
        // Reuse recent deltas across account and archive chunks. After an idle spell,
        // take a short new sample instead of averaging in the idle interval.
        static PREVIOUS: Mutex<Option<(Instant, (u64, u64), Option<f64>)>> = Mutex::new(None);
        let mut previous = PREVIOUS.lock().ok()?;
        let before = match *previous {
            Some((when, _, busy)) if when.elapsed() < Duration::from_millis(100) => return busy,
            Some((when, ticks, _)) if when.elapsed() < Duration::from_secs(2) => ticks,
            _ => { let ticks = times()?; thread::sleep(Duration::from_millis(32)); ticks }
        };
        let after = times()?;
        let total = after.1.checked_sub(before.1)?;
        let active = total.checked_sub(after.0.checked_sub(before.0)?)?;
        let busy = (total != 0).then(|| active as f64 * 100.0 / total as f64);
        *previous = Some((Instant::now(), after, busy));
        busy
    }

    pub(crate) fn sample_host_resources() -> HostResources {
        let mut mem = MemoryStatus { length: size_of::<MemoryStatus>() as u32, ..Default::default() };
        if unsafe { GlobalMemoryStatusEx(&mut mem) } == 0 { return HostResources::default(); }
        HostResources { total_ram_bytes: mem.total, avail_ram_bytes: mem.available, memory_load_pct: mem.load,
            logical_cpus: thread::available_parallelism().map_or(0, usize::from), cpu_busy_pct: cpu_busy() }
    }
}

#[cfg(windows)]
pub(crate) use host::{apply_background_priority, sample_host_resources};
#[cfg(not(windows))]
pub(crate) fn apply_background_priority() -> Result<bool> { Ok(false) }
#[cfg(not(windows))]
pub(crate) fn sample_host_resources() -> HostResources { HostResources::default() }

pub(crate) fn decision(count: usize, bytes_per_worker: u64) -> ResourceDecision {
    let mut config = Config::default();
    if let Some(limit) = std::env::var("QR_BACKTEST_MAX_WORKERS").ok().and_then(|s| s.parse::<i64>().ok()) {
        config.hard_max_workers = limit.clamp(1, 8) as usize;
    }
    decide_workers(sample_host_resources(), count, bytes_per_worker, &config)
}

pub(crate) fn archive_io_workers(count: usize) -> usize {
    decision(count, 16 << 20).workers.min(4)
}

#[cfg(test)]
thread_local! {
    pub(crate) static CAPTURED_DECISIONS: std::cell::RefCell<Option<Vec<ResourceDecision>>> =
        const { std::cell::RefCell::new(None) };
}

pub(crate) fn governed_map<T: Sync, R: Send>(items: &[T], bytes_per_worker: u64,
    op: impl Fn(&T) -> Result<R> + Sync) -> Result<Vec<R>> {
    let selected = decision(items.len(), bytes_per_worker);
    #[cfg(test)]
    if !items.is_empty() {
        CAPTURED_DECISIONS.with_borrow_mut(|log| {
            if let Some(log) = log { log.push(selected); }
        });
    }
    map_with_workers(items, selected.workers, op)
}

fn map_with_workers<T: Sync, R: Send>(items: &[T], workers: usize,
    op: impl Fn(&T) -> Result<R> + Sync) -> Result<Vec<R>> {
    if workers == 1 || items.len() <= 1 { return items.iter().map(op).collect(); }
    thread::scope(|scope| {
        let handles: Vec<_> = items.chunks(items.len().div_ceil(workers))
            .map(|chunk| scope.spawn(|| chunk.iter().map(&op).collect::<Result<Vec<_>>>()))
            .collect();
        let mut values = Vec::with_capacity(items.len());
        let mut first_error = None;
        for handle in handles {
            match handle.join().unwrap_or_else(|_| Err(Error::bad("account_worker_panicked"))) {
                Ok(chunk) => values.extend(chunk),
                Err(error) => { first_error.get_or_insert(error); }
            }
        }
        first_error.map_or(Ok(values), Err)
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    fn idle() -> HostResources {
        HostResources { total_ram_bytes: 256*GIB, avail_ram_bytes: 200*GIB, logical_cpus: 64,
                        memory_load_pct: 22, cpu_busy_pct: Some(10.0) }
    }
    fn policy(h: HostResources) -> ResourceDecision { decide_workers(h, 32, GIB, &Config::default()) }

    #[test]
    fn low_available_ram_clamps_to_single_worker() {
        let h = HostResources { total_ram_bytes: 32*GIB, avail_ram_bytes: 8*GIB + GIB/2, ..idle() };
        assert_eq!((policy(h).workers, policy(h).reason), (1, "ram_reserve_clamped"));
        assert_eq!(policy(HostResources {avail_ram_bytes: 9*GIB,..h}).workers, 2);
        assert_eq!(policy(HostResources {total_ram_bytes: 8*GIB, avail_ram_bytes: 5*GIB,..h}).reserve_ram_bytes, 4*GIB);
    }
    #[test]
    fn high_memory_load_clamps_to_single_worker() {
        assert_eq!(policy(HostResources {memory_load_pct: 85, ..idle()}).workers, 1);
    }
    #[test]
    fn high_cpu_busy_throttles_workers() {
        for (busy, limit) in [(59.0,4), (60.0,2), (75.0,1)] {
            assert_eq!(policy(HostResources {cpu_busy_pct: Some(busy), ..idle()}).workers, limit);
        }
    }
    #[test]
    fn unbounded_core_count_respects_hard_ceiling() {
        assert_eq!(policy(idle()).workers, 4);
        assert_eq!(decide_workers(idle(), 100, GIB, &Config {hard_max_workers: 100, ..Config::default()}).workers, 8);
        assert_eq!(policy(HostResources {logical_cpus: 8, ..idle()}).workers, 2);
    }
    #[test]
    fn corrupt_or_missing_telemetry_fails_safe_to_one() {
        for h in [HostResources::default(), HostResources {logical_cpus:0,..idle()},
            HostResources {avail_ram_bytes:u64::MAX,..idle()},HostResources {cpu_busy_pct:Some(f64::NAN),..idle()}] {
            assert_eq!((policy(h).workers,policy(h).reason),(1,"telemetry_unavailable_fallback_single"));
        }
    }
    #[test]
    fn governed_map_preserves_order_and_inline_single_worker() {
        let id = thread::current().id();
        assert_eq!(governed_map(&[1, 2], u64::MAX, |_| Ok(thread::current().id())).unwrap(), [id, id]);
        let items = [3,1,2,4];
        assert_eq!(map_with_workers(&items, 2, |i| Ok((*i,thread::current().id()!=id))).unwrap(),
                   [(3,true),(1,true),(2,true),(4,true)]);
        let error = map_with_workers(&items, 2, |i| match i {
            1 => Err(Error::bad("first")), 2 => Err(Error::bad("second")), _ => Ok(()) }).unwrap_err();
        assert_eq!(error.code, "first");
    }
    #[cfg(windows)]
    #[test]
    fn windows_background_priority_succeeds() { assert!(apply_background_priority().unwrap()); }
}
