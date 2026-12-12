//! The command line of a subcommand, read one argument at a time.

use std::str::FromStr;

/// What follows the subcommand on the command line, read from the left:
/// each option, with the value it takes, and each path.
pub(crate) struct Arguments<'a> {
    rest: std::slice::Iter<'a, String>,
}

impl<'a> Iterator for Arguments<'a> {
    type Item = &'a str;

    fn next(&mut self) -> Option<&'a str> {
        self.rest.next().map(String::as_str)
    }
}

impl<'a> Arguments<'a> {
    pub(crate) fn new(args: &'a [String]) -> Self {
        Self { rest: args.iter() }
    }

    /// The value that follows `option`.
    pub(crate) fn value(&mut self, option: &str) -> Result<&'a str, String> {
        self.next().ok_or(format!("{option} expects a value"))
    }

    /// The value that follows `option`, as a `T`.
    pub(crate) fn parsed<T: FromStr>(&mut self, option: &str) -> Result<T, String> {
        parse(option, self.value(option)?)
    }

    /// The value that follows `option`, as one of the kinds the engine
    /// names, or one of its settings.
    pub(crate) fn kind<T: FromStr<Err = openclare::Error>>(&mut self, option: &str) -> Result<T, String> {
        self.value(option)?.parse().map_err(|e: openclare::Error| e.to_string())
    }

    /// The value that follows `option`, kept: a path, mostly.
    pub(crate) fn owned(&mut self, option: &str) -> Result<String, String> {
        self.value(option).map(str::to_string)
    }
}

/// The options of a subcommand, as its command line sets them.
pub(crate) trait CommandLine<'a>: Default {
    /// Takes `arg`, an option or a path, and the value it takes from `rest`.
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String>;

    /// The options `args` set, read from the left.
    fn read(args: &'a [String]) -> Result<Self, String> {
        let mut options = Self::default();
        let mut rest = Arguments::new(args);
        while let Some(arg) = rest.next() {
            options.take(arg, &mut rest)?;
        }
        Ok(options)
    }
}

/// `text`, the value of option `name`, as a `T`.
pub(crate) fn parse<T: FromStr>(name: &str, text: &str) -> Result<T, String> {
    text.parse().map_err(|_| format!("invalid value '{text}' for {name}"))
}

/// The error of an option no subcommand takes.
pub(crate) fn unknown(flag: &str) -> Result<(), String> {
    Err(format!("unknown option '{flag}'"))
}
