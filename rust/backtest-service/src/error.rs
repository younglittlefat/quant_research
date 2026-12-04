use std::fmt;

#[derive(Debug, PartialEq, Eq)]
pub struct Error {
    pub code: &'static str,
    pub status: u16,
}

pub type Result<T> = std::result::Result<T, Error>;

impl Error {
    pub const fn new(code: &'static str, status: u16) -> Self {
        Self { code, status }
    }

    pub const fn bad(code: &'static str) -> Self {
        Self::new(code, 400)
    }

    pub const fn unavailable() -> Self {
        Self::new("service_unavailable", 503)
    }
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.code)
    }
}

impl std::error::Error for Error {}

impl From<mysql::Error> for Error {
    fn from(_: mysql::Error) -> Self {
        Self::unavailable()
    }
}
