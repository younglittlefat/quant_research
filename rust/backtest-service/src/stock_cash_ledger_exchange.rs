//! Independent checks for the frozen FIRE 601989 integer exchange.
use super::*;
use crate::stock_cash_account::Exchange;

const OLD: &str = "601989.SH";
const NEW: &str = "600150.SH";
pub(super) const RIGHTS: &str = "RIGHTS:601989_20250904";
const EVENT: &str = "601989_20250904";
const PROTOCOL: &str = "87d77e94148cbf465de22a12a0cec0c636032b0a9c894d13183b66854be7420b";
const ISSUER: &str = "90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c";
const NUMERATOR: i64 = 1339;
const DENOMINATOR: i64 = 10000;

pub(super) fn exchange_error(detail: &str) -> AuditError {
    mismatch("stock_cash_audit_exchange", detail)
}

pub(super) struct ExchangeAudit {
    old: usize,
    new: usize,
    record: NaiveDate,
    lock: NaiveDate,
    release: NaiveDate,
    endpoint: &'static str,
    quantity: i64,
    units: i64,
    ratio: i64,
    lot_dates: Option<(usize, usize)>,
}

#[derive(Default)]
pub(super) struct RightsDay {
    phase: Option<&'static str>,
    before: i64,
    after: i64,
    mark: f64,
    old_transfer: f64,
    new_transfer: f64,
}

impl ExchangeAudit {
    pub(super) fn new(
        market: &Market,
        positions: &BTreeMap<(usize, usize), &Row>,
    ) -> Result<Option<Self>> {
        let Some(exchange) = market.input.share_exchange else {
            return Ok(None);
        };
        let endpoint = match exchange {
            Exchange::Fire601989Floor => "floor",
            Exchange::Fire601989Ceil => "ceil",
            _ => {
                return Err(issue(
                    "stock_cash_audit_unsupported_exchange",
                    "exchange is outside the frozen FIRE 601989 audit",
                ))
            }
        };
        if market.input.dividend_income {
            return Err(exchange_error(
                "mixed dividend exchange has no verified tax protocol",
            ));
        }
        let instrument = |symbol| {
            market
                .symbols
                .get(symbol)
                .copied()
                .filter(|&code| market.stock(code))
        };
        let old =
            instrument(OLD).ok_or_else(|| exchange_error("exchange predecessor stock missing"))?;
        let new =
            instrument(NEW).ok_or_else(|| exchange_error("exchange successor stock missing"))?;
        let record = date("2025-09-04")?;
        let lock = date("2025-09-05")?;
        let release = date("2025-09-16")?;
        let quantity = market
            .sessions
            .binary_search(&record)
            .ok()
            .filter(|i| market.range.contains(i))
            .map_or(Ok(0), |i| closing(positions, i, old))?;
        let ratio = quantity
            .checked_mul(NUMERATOR)
            .ok_or_else(|| exchange_error("exchange quantity overflow"))?;
        let units = ratio / DENOMINATOR + i64::from(endpoint == "ceil" && ratio % DENOMINATOR != 0);
        if quantity < 0 || quantity > 0 && units == 0 {
            return Err(exchange_error(
                "invalid record shares or zero successor endpoint",
            ));
        }
        if quantity > 0 {
            for day in [lock, release] {
                if day <= market.sessions[market.range.end - 1] && market.index(day).is_err() {
                    return Err(exchange_error("funded exchange session is missing"));
                }
            }
            for action in market
                .input
                .actions
                .iter()
                .filter(|action| action.ts_code == OLD)
            {
                let source_record = date(&action.record_date)?;
                let settlement = action.pay_session.as_deref().map(date).transpose()?;
                let relevant = action.share_ratio != 0.0
                    || action.cash_per_share.as_f64() != Some(0.0)
                    || action.taxable_bonus_per_share.as_f64() != Some(0.0);
                if relevant
                    && source_record <= record
                    && settlement.is_none_or(|d| d > record)
                    && market
                        .sessions
                        .binary_search(&source_record)
                        .ok()
                        .filter(|i| market.range.contains(i))
                        .map_or(Ok(0), |i| closing(positions, i, old))?
                        > 0
                {
                    return Err(exchange_error(
                        "predecessor has unpaid corporate entitlement at capture",
                    ));
                }
            }
        }
        Ok(Some(Self {
            old,
            new,
            record,
            lock,
            release,
            endpoint,
            quantity,
            units,
            ratio,
            lot_dates: None,
        }))
    }

    pub(super) fn old_trading_closed(&self, index: usize, market: &Market, code: usize) -> bool {
        code == self.old && market.sessions[index] >= self.lock
    }

    pub(super) fn capture_tax_lot(
        &mut self,
        index: usize,
        market: &Market,
        lots: &TaxLots,
    ) -> Result<()> {
        if market.sessions[index] != self.record || self.quantity == 0 {
            return Ok(());
        }
        let Some([lot]) = lots.holdings.get(&self.old).map(Vec::as_slice) else {
            return Err(exchange_error(
                "record inventory must be one acquired predecessor lot",
            ));
        };
        if lot.shares != self.quantity || lot.legacy_basis != 0.0 || !lot.recorded.is_empty() {
            return Err(exchange_error(
                "record lot quantity or zero-basis requirement differs",
            ));
        }
        self.lot_dates = Some((lot.acquired, lot.available));
        Ok(())
    }

    pub(super) fn tax_open<'a>(
        &self,
        index: usize,
        market: &Market,
        lots: &mut TaxLots<'a>,
        locked: &mut Option<AuditTaxLot<'a>>,
    ) -> Result<()> {
        let day = market.sessions[index];
        if day == self.lock {
            let previous = lots.holdings.remove(&self.old).unwrap_or_default();
            if self.quantity > 0 {
                let [mut lot]: [_; 1] = previous
                    .try_into()
                    .map_err(|_| exchange_error("lock predecessor lot differs"))?;
                if lot.legacy_basis != 0.0
                    || lot.shares != self.quantity
                    || Some((lot.acquired, lot.available)) != self.lot_dates
                {
                    return Err(exchange_error("lock changed the recorded predecessor lot"));
                }
                lot.shares = self.units;
                *locked = Some(lot);
            } else if !previous.is_empty() {
                return Err(exchange_error(
                    "lock has predecessor inventory without captured entitlement",
                ));
            }
        }
        if day == self.release && self.quantity > 0 {
            let mut lot = locked
                .take()
                .ok_or_else(|| exchange_error("no locked lot at release"))?;
            lot.available = lot.available.max(index);
            lots.holdings.entry(self.new).or_default().push(lot);
        }
        Ok(())
    }

    pub(super) fn day(&self, index: usize, market: &Market) -> Result<RightsDay> {
        let day = market.sessions[index];
        let mut movement = RightsDay::default();
        if self.quantity == 0 {
            return Ok(movement);
        }
        if day == self.record {
            movement.phase = Some("capture");
        } else if (self.lock..=self.release).contains(&day) {
            movement.mark = market.input.quotes[index][self.new]
                .close
                .filter(|price| positive(*price))
                .ok_or_else(|| exchange_error("same-session raw successor close missing"))?;
            let value = self.units as f64 * movement.mark;
            if day == self.lock {
                movement.phase = Some("lock");
                movement.after = self.units;
                movement.old_transfer = -value;
            } else if day == self.release {
                movement.phase = Some("release");
                movement.before = self.units;
                movement.new_transfer = value;
            } else {
                movement.phase = Some("locked_carry");
                movement.before = self.units;
                movement.after = self.units;
            }
        }
        Ok(movement)
    }

    pub(super) fn open(
        &self,
        rights: &RightsDay,
        index: usize,
        inventory: &mut BTreeMap<usize, Vec<Lot>>,
        movements: &mut BTreeMap<usize, InstrumentDay>,
    ) -> Result<()> {
        match rights.phase {
            Some("lock") => {
                let previous = inventory.remove(&self.old).unwrap_or_default();
                let [lot]: [_; 1] = previous.try_into().map_err(|_| {
                    exchange_error("recorded inventory must be one predecessor lot")
                })?;
                if lot.shares != self.quantity
                    || Some((lot.acquired, lot.available)) != self.lot_dates
                {
                    return Err(exchange_error(
                        "recorded predecessor lot changed before lock",
                    ));
                }
                movements.entry(self.old).or_default().adjustment = -self.quantity;
            }
            Some("release") => {
                let (acquired, available) = self
                    .lot_dates
                    .ok_or_else(|| exchange_error("release has no acquired predecessor lot"))?;
                inventory.entry(self.new).or_default().push(Lot {
                    acquired,
                    available: available.max(index),
                    shares: self.units,
                });
                movements.entry(self.new).or_default().adjustment = self.units;
            }
            _ => {}
        }
        Ok(())
    }

    pub(super) fn verify_security(
        &self,
        code: usize,
        rights: &RightsDay,
        row: &Row,
        checks: &mut Checks,
    ) -> Result<f64> {
        let transfer = if code == self.old {
            rights.old_transfer
        } else if code == self.new {
            rights.new_transfer
        } else {
            0.0
        };
        if row.text("instrument_type")? != "security"
            || row.maybe_text("exchange_event_id")?
                != (code == self.old || code == self.new).then_some(EVENT)
        {
            return Err(exchange_error("security exchange classification differs"));
        }
        checks.amount(
            "security noncash transfer",
            row.num("noncash_transfer_cny")?,
            transfer,
        )?;
        Ok(transfer)
    }

    pub(super) fn verify_day(
        &self,
        market: &Market,
        index: usize,
        rights: &RightsDay,
        rows: &[&Row],
        position: Option<&Row>,
        previous_mark: &mut Option<f64>,
        nav: f64,
        checks: &mut Checks,
    ) -> Result<(f64, f64)> {
        let Some(phase) = rights.phase else {
            if !rows.is_empty() || position.is_some() {
                return Err(exchange_error("unexpected rights ledger or position row"));
            }
            return Ok((0.0, 0.0));
        };
        let [row] = rows else {
            return Err(exchange_error("missing or duplicated rights ledger row"));
        };
        let (acquired, available) = self
            .lot_dates
            .ok_or_else(|| exchange_error("capture has no independently checked tax lot"))?;
        let release_available = market
            .sessions
            .get(available)
            .unwrap_or(&self.release)
            .max(&self.release);
        for (field, expected) in [
            ("event_id", EVENT),
            ("phase", phase),
            ("old_code", OLD),
            ("new_code", NEW),
            ("rights_code", RIGHTS),
            ("endpoint", self.endpoint),
            ("protocol_sha", PROTOCOL),
            ("source_sha", ISSUER),
        ] {
            if row.text(field)? != expected {
                return Err(exchange_error(field));
            }
        }
        if row.day("acquired")? != market.sessions[acquired]
            || market.sessions.get(available).copied() != row.maybe_date("original_available")?
            || row.day("released_available")? != *release_available
        {
            return Err(exchange_error("rights acquired and available dates differ"));
        }
        let adjustment = rights.after - rights.before;
        let value = rights.after as f64 * rights.mark;
        for (field, expected) in [
            ("record_old_quantity", self.quantity),
            ("selected_integer_units", self.units),
            ("numerator", self.ratio),
            ("denominator", DENOMINATOR),
            ("remainder", self.ratio % DENOMINATOR),
            ("rights_before", rights.before),
            ("rights_after", rights.after),
            ("rights_adjustment", adjustment),
            (
                "old_share_adjustment",
                if phase == "lock" { -self.quantity } else { 0 },
            ),
            (
                "new_share_adjustment",
                if phase == "release" { self.units } else { 0 },
            ),
        ] {
            if row.int(field)? != expected {
                return Err(exchange_error(field));
            }
        }
        for (field, expected) in [
            ("taxable_per_share", 0.0),
            ("raw_new_close", rights.mark),
            ("rights_market_value", value),
            ("noncash_transfer_net_cny", 0.0),
            ("cash_delta", 0.0),
            ("fee_cny", 0.0),
            ("dividend_cny", 0.0),
        ] {
            checks.amount(field, row.num(field)?, expected)?;
        }
        let transfer = -(rights.old_transfer + rights.new_transfer);
        let expected: BTreeMap<_, _> = [
            (OLD, rights.old_transfer),
            (NEW, rights.new_transfer),
            (RIGHTS, transfer),
        ]
        .into_iter()
        .filter(|(_, value)| *value != 0.0)
        .collect();
        let observed: BTreeMap<String, f64> = serde_json::from_str(row.text("noncash_transfers")?)
            .map_err(|_| exchange_error("invalid bilateral noncash transfers"))?;
        if observed.len() != expected.len() {
            return Err(exchange_error("bilateral noncash transfer sides differ"));
        }
        for (side, amount) in expected {
            checks.amount(
                "exchange noncash transfer",
                *observed
                    .get(side)
                    .ok_or_else(|| exchange_error("missing noncash transfer side"))?,
                amount,
            )?;
        }
        if phase == "capture" {
            if position.is_some() {
                return Err(exchange_error(
                    "record capture created a rights position before lock",
                ));
            }
            return Ok((0.0, 0.0));
        }
        let position = position.ok_or_else(|| exchange_error("missing noncash rights position"))?;
        if position.day("trade_date")? != market.sessions[index]
            || position.text("instrument_type")? != "noncash_right"
            || position.text("exchange_event_id")? != EVENT
            || position.yes("stale_valuation")?
            || position.int("fill_quantity")? != 0
            || position.int("position_before")? != rights.before
            || position.int("position_after")? != rights.after
            || position.int("position_adjustment")? != adjustment
        {
            return Err(exchange_error(
                "rights position clock, quantities or type differ",
            ));
        }
        let pnl = rights.before as f64 * (rights.mark - previous_mark.unwrap_or(rights.mark))
            + adjustment as f64 * rights.mark
            - transfer;
        for (field, amount) in [
            ("valuation_price", rights.mark),
            ("market_value", value),
            ("pnl_contribution_cny", pnl),
            ("noncash_transfer_cny", transfer),
        ] {
            checks.amount(field, position.num(field)?, amount)?;
        }
        checks.close(
            "noncash rights weight",
            position.num("weight")?,
            value / nav,
            RATE,
        )?;
        *previous_mark = Some(rights.mark);
        Ok((value, pnl))
    }
}
