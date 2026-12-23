//! Helper for `tests/parity/compare.py`. Reads one host per line on stdin and
//! prints the suffix and registrable domain for each option combination.

use publicsuffix2::{List, MatchOpts, Normalizer};
use std::io::{BufRead, Write};

fn main() {
    let path = std::env::args().nth(1).expect("usage: parity <list file>");
    let list = List::from_file(path).expect("list should load");
    let puny = Normalizer::ps2();
    let unicode = Normalizer {
        idna_ascii: false,
        ..Normalizer::ps2()
    };
    let mut out = std::io::stdout().lock();
    for host in std::io::stdin().lock().lines() {
        let host = host.expect("stdin should be UTF-8");
        let mut fields = Vec::new();
        // The order must match MODES in compare.py.
        for normalizer in [&puny, &unicode] {
            for wildcard in [true, false] {
                for strict in [false, true] {
                    let opts = MatchOpts {
                        wildcard,
                        strict,
                        normalizer: Some(normalizer),
                        ..MatchOpts::default()
                    };
                    for value in [list.tld(&host, opts), list.sld(&host, opts)] {
                        // "-" stands for None. It is not a valid host here.
                        fields.push(value.map_or("-".into(), |v| v.into_owned()));
                    }
                }
            }
        }
        writeln!(out, "{}", fields.join("\t")).expect("stdout");
    }
}
