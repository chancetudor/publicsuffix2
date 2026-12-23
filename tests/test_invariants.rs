//! Behavior that downstream users depend on. Do not change it without a
//! decision to break them.

use publicsuffix2::{List, MatchOpts, Normalizer};

const NO_IDNA: Normalizer = Normalizer {
    lowercase: true,
    strip_trailing_dot: false,
    idna_ascii: false,
};

fn opts(wildcard: bool, strict: bool) -> MatchOpts<'static> {
    MatchOpts {
        wildcard,
        strict,
        normalizer: Some(&NO_IDNA),
        ..MatchOpts::default()
    }
}

#[test]
fn unicode_host_does_not_match_punycode_only_list() {
    // A plain list with no section markers.
    let list: List = "com\nxn--fiqs8s\n".parse().unwrap();
    assert_eq!(list.tld("www.测试域名.中国", opts(false, true)), None);
    assert_eq!(
        list.tld("www.测试域名.中国", opts(false, false)).as_deref(),
        Some("中国")
    );
}

#[test]
fn trailing_dot_gives_none_without_stripping() {
    let list = List::default();
    assert_eq!(list.tld("example.com.", opts(true, false)), None);
}

#[test]
fn parent_of_a_wildcard_rule_is_a_suffix() {
    let list: List = "app\n*.run.app\n".parse().unwrap();
    for strict in [false, true] {
        assert_eq!(
            list.tld("www.run.app", opts(false, strict)).as_deref(),
            Some("run.app")
        );
    }
}

#[test]
fn unlisted_suffix_without_wildcard_gives_last_label() {
    let list = List::default();
    assert_eq!(
        list.tld("site.default", opts(false, false)).as_deref(),
        Some("default")
    );
    assert_eq!(list.tld("site.default", opts(false, true)), None);
}
