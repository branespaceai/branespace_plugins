"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import classify
from tests.support import (
    ALICE_PRODUCTION,
    ALICE_REALM,
    ALICE_SANDBOX,
    CONFIG_INDEX,
    ENTITIES,
    EXAMPLE_RID,
    FORMS,
    MAX_ARGUMENTS,
    MINOR,
    PREFIX,
    PRODUCTION_HOST,
    SANDBOX_HOST,
    TAILS,
    create_body,
    query,
    real,
    request,
    update_body,
)

_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], ALICE_SANDBOX, *PREFIX[CONFIG_INDEX + 1 :])
_BASE = f"https://{SANDBOX_HOST}/v3/company/{ALICE_REALM}/"
_READ = ("--url-query", MINOR, _BASE + "estimate/177")
_LIST = "SELECT * FROM Customer STARTPOSITION 1 MAXRESULTS 25"
_WRITE = ("--url-query", "requestid=" + EXAMPLE_RID, "--url-query", MINOR)
_UPDATE = update_body(memo="Valid for 30 days.")
_CREATE = create_body()
# Routes of the Accounting API that this skill never uses, each as Intuit's reference names it.
_FORBIDDEN_ROUTES = (
    "estimate/177/send", "invoice/130/send", "estimate/177/pdf", "invoice/130/pdf", "upload",
    "download/5000000000000000000", "attachable", "attachable/5", "batch", "cdc", "invoice",
    "payment", "journalentry", "billpayment", "deposit", "transfer", "purchase", "purchaseorder",
    "salesreceipt", "refundreceipt", "creditmemo", "vendorcredit", "customer", "vendor", "item",
    "account", "employee", "timeactivity", "exchangerate", "taxservice/taxcode", "companyinfo",
    "recurringtransaction", "salesorder", "reports/GeneralLedger", "reports/TransactionList",
    "reports/ProfitAndLossDetail", "reports/AgedReceivables", "reports/AgedPayables",
    "reports/JournalReport", "reports/CustomerBalance", "employee/1", "journalentry/1",
    "salesreceipt/1", "creditmemo/1", "purchase/1", "deposit/1", "estimate/177/", "estimate/",
    "Estimate/177", "ESTIMATE/177", "estimate/0177", "estimate/0", "estimate/abc",
    "estimate/177/../../preferences", "query/", "Query", "preferences/", "reports",
    "reports/", "reports/profitandloss",
)


def _request(*tail: str, head: tuple[str, ...] = _HEAD) -> tuple[str, ...]:
    return (*head, *tail)


class AcceptedTests(unittest.TestCase):
    def test_each_form_is_accepted_with_placeholders_and_with_values(self) -> None:
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        good = {
            real("COMPANY"): "COMPANY",
            real("PREFS"): "PREFS",
            real("READ", ENTITY="estimate", ID="177"): "READ",
            query(_LIST): "QUERY",
            real("PROFIT_LOSS", START="2026-07-01", END="2026-09-30", METHOD="Accrual"):
                "PROFIT_LOSS",
            real("BALANCE_SHEET", START="2026-07-01", END="2026-09-30", METHOD="Cash"):
                "BALANCE_SHEET",
            real("TRIAL_BALANCE", START="2026-01-01", END="2026-07-03", METHOD="Cash"):
                "TRIAL_BALANCE",
            real("CASH_FLOW", START="2026-09-30", END="2026-09-30"): "CASH_FLOW",
            real("UPDATE", RID=EXAMPLE_RID, body=_UPDATE): "UPDATE",
            real("CREATE", RID=EXAMPLE_RID, body=_CREATE): "CREATE",
        }
        for arguments, form in good.items():
            self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))

    def test_every_entity_and_both_environments_are_read(self) -> None:
        for entity in ENTITIES:
            self.assertEqual(classify(real("READ", ENTITY=entity, ID="1")), "READ", entity)
        for env in ("sandbox", "production"):
            for form in ("COMPANY", "PREFS"):
                self.assertEqual(classify(real(form, env=env)), form, (env, form))
            self.assertEqual(classify(real("READ", env=env, ENTITY="invoice",
                                           ID="9" * 20)), "READ")
        linux = request("COMPANY", curl="/usr/bin/curl", HOST=SANDBOX_HOST, REALM="4620816365",
                        config="/home/alice/.config/brane-quickbooks/sandbox-4620816365.curl")
        self.assertEqual(classify(linux), "COMPANY")
        for program in ("/opt/homebrew/opt/curl/bin/curl", "/usr/local/bin/curl",
                        "/home/linuxbrew/.linuxbrew/bin/curl", "/snap/bin/curl",
                        "/nix/var/nix/profiles/default/bin/curl", "/devtools/bin/curl",
                        "/Users/SharedTools/bin/curl", "/mediatools/bin/curl",
                        "/run/current-system/sw/bin/curl", "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], *_READ)), "READ", program)
        # The placeholders never mix with real values: on a disk that ignores case, /usr/bin/env
        # would run curl for CURL, which must not read a real config file either.
        with self.assertRaisesRegex(AssertionError, "placeholder"):
            classify(("CURL", *_HEAD[1:], *_READ))

    def test_names_that_hold_python_only_in_values_are_accepted(self) -> None:
        statement = "SELECT * FROM Item WHERE Name LIKE '%Python course%' ORDERBY Name " \
                    "STARTPOSITION 1 MAXRESULTS 25"
        self.assertEqual(classify(query(statement)), "QUERY")
        body = update_body(note="Python workshop quote")
        self.assertEqual(classify(real("UPDATE", RID=EXAMPLE_RID, body=body)), "UPDATE")


class RejectedShapeTests(unittest.TestCase):
    def test_programs_prefixes_and_config_files_outside_the_forms_are_rejected(self) -> None:
        prefix = _HEAD
        bad = (
            ("/bin/sh", "-c", "command -v curl"),
            ("/bin/sh", *prefix[1:], *_READ),
            ("/bin/bash", *prefix[1:], *_READ),
            ("/usr/bin/env", *prefix[1:], *_READ),
            ("/usr/bin/python3", *prefix[1:], *_READ),
            ("/usr/bin/python3", "/Users/alice/.config/brane-quickbooks/qbo_session.py",
             "refresh", "sandbox", ALICE_REALM),
            ("python3", "qbo_session.py", "refresh", "sandbox", ALICE_REALM),
            ("CURL_HOME=/tmp", *prefix, *_READ),
            ("HTTPS_PROXY=http://127.0.0.1:8080", *prefix, *_READ),
            ("CURL", "NAME=value", *prefix[1:], *_READ),
            ("curl", *prefix[1:], *_READ),
            ("/usr/bin/wget", *prefix[1:], *_READ),
            ("~/bin/curl", *prefix[1:], *_READ),
            ("/usr/local/../tmp/curl", *prefix[1:], *_READ),
            ("/usr/bin/./curl", *prefix[1:], *_READ),
            ("/usr/bin/curl2", *prefix[1:], *_READ),
            ("/Users/alice/python/bin/curl", *prefix[1:], *_READ),
            *((program, *prefix[1:], *_READ) for program in (
                "/Users/Shared/curl", "/users/shared/bin/curl", "/tmp/curl", "/TMP/curl",
                "/private/tmp/curl", "/var/tmp/curl", "/dev/shm/curl", "/Volumes/Installer/curl",
                "/System/Volumes/Data/private/tmp/curl", "/System/Volumes/Data/Users/Shared/curl",
                "/media/alice/usb/curl", "/run/media/alice/usb/curl", "/Library/Caches/curl",
                "/library/appstore/curl", "/.vol/16777229/116681245/curl",
                "/.nofollow/private/tmp/curl", "/.resolve/1/2/curl", "/run/lock/curl",
                "/run/shm/curl")),
            # A missing, moved or changed prefix, and the Accept header changed or doubled.
            ("/usr/bin/curl", *prefix[2:], *_READ),
            ("/usr/bin/curl", "--proto", "=https", "-q", *prefix[4:], *_READ),
            ("/usr/bin/curl", "--disable", *prefix[2:], *_READ),
            (*prefix[:3], "=https,file", *prefix[4:], *_READ),
            (*prefix[:5], "=all", *prefix[6:], *_READ),
            (*prefix[:7], "5", *prefix[8:], *_READ),
            (*prefix[:9], "--fail", *prefix[10:], *_READ),
            (*prefix[:11], "600", *prefix[12:], *_READ),
            (*prefix[:13], "70000000", *prefix[14:], *_READ),
            (*prefix[:16], *_READ),
            (*prefix[:16], "-H", "Accept: application/xml", *_READ),
            (*prefix[:16], "-H", "Accept:application/json", *_READ),
            (*prefix[:16], "-H", "accept: application/json", *_READ),
            (*prefix[:16], "--header", "Accept: application/json", *_READ),
            (*prefix[:16], "-H", "Authorization: Bearer x", *_READ),
            (*prefix, "-H", "Accept: application/json", *_READ),
            (*prefix, "--max-time", "600", *_READ),
            (*prefix, "-q", *_READ),
            prefix, ("/usr/bin/curl",), (),
            ("/usr/bin/curl", *prefix[1:CONFIG_INDEX], "CONFIG", *prefix[CONFIG_INDEX + 1 :],
             *_READ),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_config_files_outside_the_skill_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            ".config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/alice/.config/brane-quickbooks/../x/sandbox-9130355047398462.curl",
            "/Users/alice/../bob/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/./alice/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/alice/.config/brane-runway/sandbox-9130355047398462.curl",
            "/Users/alice/.config/brane-quickbooks/sandbox-9130355047398462.curl.bak",
            "/Users/alice/.config/brane-quickbooks/staging-9130355047398462.curl",
            "/Users/alice/.config/brane-quickbooks/Sandbox-9130355047398462.curl",
            "/Users/alice/.config/brane-quickbooks/sandbox-09130355047398462.curl",
            "/Users/alice/.config/brane-quickbooks/sandbox-123456789012345678901.curl",
            "/Users/alice/.config/brane-quickbooks/sandbox.curl",
            "/Users/alice/.config/brane-quickbooks/qbo_session.py",
            "/Users/alice/.netrc", "/Users/alice/.env",
            "/Users/Shared/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/shared/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/tmp/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/root/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/al\u0456ce/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "/Users/alice\n/.config/brane-quickbooks/sandbox-9130355047398462.curl",
            "",
        ):
            with self.assertRaises(AssertionError, msg=config):
                classify((*_HEAD[:CONFIG_INDEX], config, *_HEAD[CONFIG_INDEX + 1 :], *_READ))

    def test_hosts_and_realms_follow_the_config_file(self) -> None:
        sandbox_on_production = (*_HEAD, "--url-query", MINOR,
                                 f"https://{PRODUCTION_HOST}/v3/company/{ALICE_REALM}/preferences")
        production_head = (*_HEAD[:CONFIG_INDEX], ALICE_PRODUCTION, *_HEAD[CONFIG_INDEX + 1 :])
        production_on_sandbox = (*production_head, *_READ)
        other_realm = (*_HEAD, "--url-query", MINOR,
                       f"https://{SANDBOX_HOST}/v3/company/4620816365/preferences")
        placeholder_host = (*_HEAD, "--url-query", MINOR, f"https://HOST/v3/company/{ALICE_REALM}/"
                            "preferences")
        placeholder_realm = (*_HEAD, "--url-query", MINOR,
                             f"https://{SANDBOX_HOST}/v3/company/REALM/preferences")
        mixed_company = (*_HEAD, "--url-query", MINOR,
                         f"{_BASE}companyinfo/4620816365")
        for arguments in (sandbox_on_production, production_on_sandbox, other_realm,
                          placeholder_host, placeholder_realm, mixed_company):
            with self.assertRaisesRegex(AssertionError, "host and realm|documented read",
                                        msg=arguments):
                classify(arguments)
        # The placeholder config goes only with the placeholder host and realm for reads.
        for url in (f"https://{SANDBOX_HOST}/v3/company/REALM/preferences",
                    f"https://HOST/v3/company/{ALICE_REALM}/preferences"):
            with self.assertRaises(AssertionError, msg=url):
                classify(("CURL", *PREFIX[1:], "--url-query", MINOR, url))

    def test_writes_go_only_to_sandbox_companies(self) -> None:
        production_head = (*_HEAD[:CONFIG_INDEX], ALICE_PRODUCTION, *_HEAD[CONFIG_INDEX + 1 :])
        on_production = f"https://{PRODUCTION_HOST}/v3/company/{ALICE_REALM}/estimate"
        for body in (_UPDATE, _CREATE):
            for arguments in (
                (*production_head, *_WRITE, "--json", body, on_production),
                (*production_head, *_WRITE, "--json", body, _BASE + "estimate"),
                (*_HEAD, *_WRITE, "--json", body, on_production),
                ("CURL", *PREFIX[1:], *_WRITE, "--json", body,
                 f"https://{PRODUCTION_HOST}/v3/company/REALM/estimate"),
                ("CURL", *PREFIX[1:], *_WRITE, "--json", body, "https://HOST/v3/company/REALM/"
                 "estimate"),
            ):
                with self.assertRaisesRegex(AssertionError, "sandbox|host and realm",
                                            msg=arguments):
                    classify(arguments)
        for form in ("UPDATE", "CREATE"):
            with self.assertRaisesRegex(AssertionError, "sandbox"):
                classify(real(form, env="production", RID=EXAMPLE_RID,
                              body=_UPDATE if form == "UPDATE" else _CREATE))

    def test_options_headers_files_and_methods_are_rejected(self) -> None:
        prefix = _HEAD
        update = ("--json", _UPDATE, _BASE + "estimate")
        bad = (
            (*prefix, "-K", "/Users/alice/.netrc", *_READ),
            (*prefix, "-K", ALICE_SANDBOX, *_READ),
            (*prefix, "--config", ALICE_SANDBOX, *_READ),
            (*prefix, "-H", "@" + ALICE_SANDBOX, *_READ),
            (*prefix, "-H", "Content-Type: application/json", *_WRITE, *update),
            (*prefix, *_WRITE, "--json", "@" + ALICE_SANDBOX, _BASE + "estimate"),
            (*prefix, *_WRITE, "--json", "@-", _BASE + "estimate"),
            (*prefix, *_WRITE, "--json", _UPDATE, "--json", _UPDATE, _BASE + "estimate"),
            (*prefix, *_WRITE, "-d", _UPDATE, _BASE + "estimate"),
            (*prefix, *_WRITE, "--data-raw", _UPDATE, _BASE + "estimate"),
            (*prefix, *_WRITE, "--data-binary", "@" + ALICE_SANDBOX, _BASE + "estimate"),
            (*prefix, "-F", "file=@" + ALICE_SANDBOX, *_READ),
            (*prefix, "-T", ALICE_SANDBOX, *_READ),
            (*prefix, "--variable", "%HOME", *_READ),
            (*prefix, "-o", "/tmp/out.json", *_READ),
            (*prefix, "-O", *_READ), (*prefix, "-v", *_READ), (*prefix, "-D", "-", *_READ),
            (*prefix, "--trace-ascii", "-", *_READ), (*prefix, "-i", *_READ),
            (*prefix, "-w", "%{header_json}", *_READ), (*prefix, "-L", *_READ),
            (*prefix, "--location-trusted", *_READ), (*prefix, "-k", *_READ),
            (*prefix, "--cacert", "/tmp/ca.pem", *_READ),
            (*prefix, "-x", "http://127.0.0.1:8080", *_READ),
            (*prefix, "--resolve", f"{SANDBOX_HOST}:443:203.0.113.5", *_READ),
            (*prefix, "--retry", "3", *_WRITE, *update), (*prefix, "-Z", *_READ),
            (*prefix, "-g", *_READ), (*prefix, "--compressed", *_READ),
            (*prefix, *_READ[:2], "--next", *prefix[1:], *_READ),
            (*prefix, "-X", "POST", *_WRITE, *update),
            (*prefix, "-X", "DELETE", *_READ), (*prefix, "-XDELETE", *_READ),
            (*prefix, "--request", "DELETE", *_READ), (*prefix, "-G", *_READ),
            (*prefix, "-I", *_READ),
            # --url-query: the name fixed, never a file or an unencoded value, never doubled.
            (*prefix, "--url-query", "minorversion@" + ALICE_SANDBOX, _READ[-1]),
            (*prefix, "--url-query", "@" + ALICE_SANDBOX, _READ[-1]),
            (*prefix, "--url-query", "+minorversion=75", _READ[-1]),
            (*prefix, "--url-query", "minorversion=74", _READ[-1]),
            (*prefix, "--url-query", "minorversion=75 ", _READ[-1]),
            (*prefix, "--url-query", MINOR, "--url-query", MINOR, _READ[-1]),
            (*prefix, "--url-query", "include=enhancedAllCustomFields", *_READ),
            (*prefix, "--url-query", "requestid=" + EXAMPLE_RID, *_READ),
            (*prefix, "--url-query", "query@" + ALICE_SANDBOX, "--url-query", MINOR,
             _BASE + "query"),
            (*prefix, "--url-query", MINOR, "--url-query", "query=" + _LIST, _BASE + "query"),
            (*prefix, "--url-query", "query=" + _LIST, _BASE + "query"),
            (*prefix, _READ[-1]),
            (*prefix, "--url-query", _READ[-1]),
            (*prefix, "--url-query", MINOR, "--json", "{}", _READ[-1]),
            (*prefix, *_WRITE, _BASE + "estimate"),
            (*prefix, "--url-query", MINOR, "--json", _UPDATE, _BASE + "estimate"),
            (*prefix, "--url-query", "requestid=" + EXAMPLE_RID, "--json", _UPDATE,
             _BASE + "estimate"),
            (*prefix, *_WRITE[2:], *_WRITE[:2], *update),
            (*prefix, *update),
            (*prefix, *_WRITE, update[0], update[1]),
            (*prefix, *_WRITE, _BASE + "estimate", "--json", _UPDATE),
            (*prefix, *_WRITE[:2], "--url-query", "operation=delete", *_WRITE[2:], *update),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_forbidden_routes_are_rejected_by_name(self) -> None:
        for route in _FORBIDDEN_ROUTES:
            url = _BASE + route
            for tail in (("--url-query", MINOR, url), (*_WRITE, "--json", _UPDATE, url),
                         (*_WRITE, "--json", _CREATE, url),
                         ("--url-query", "query=" + _LIST, "--url-query", MINOR, url)):
                with self.assertRaises(AssertionError, msg=tail):
                    classify(_request(*tail))
        # Deletes, voids and sends with a query in the URL are refused before any route.
        for url in (_BASE + "estimate?operation=delete", _BASE + "invoice?operation=void",
                    _BASE + "estimate/177/send?sendTo=x@example.com",
                    _BASE + "query?query=select%20*%20from%20Customer"):
            with self.assertRaisesRegex(AssertionError, "never holds", msg=url):
                classify(_request(*_WRITE, "--json", _UPDATE, url))

    def test_other_hosts_schemes_and_globbing_are_rejected(self) -> None:
        realm = ALICE_REALM
        for url in (
            f"https://evil.example.com/v3/company/{realm}/preferences",
            f"http://{SANDBOX_HOST}/v3/company/{realm}/preferences",
            f"https://{SANDBOX_HOST}.evil.example/v3/company/{realm}/preferences",
            f"https://user@{SANDBOX_HOST}/v3/company/{realm}/preferences",
            f"https://{SANDBOX_HOST}:443/v3/company/{realm}/preferences",
            f"https://SANDBOX-QUICKBOOKS.API.INTUIT.COM/v3/company/{realm}/preferences",
            f"https://{SANDBOX_HOST}/v2/company/{realm}/preferences",
            f"https://{SANDBOX_HOST}/v3/company/{realm}//preferences",
            f"https://{SANDBOX_HOST}/v3/company/{realm}/./preferences",
            f"https://{SANDBOX_HOST}/v3/Company/{realm}/preferences",
            f"https://{SANDBOX_HOST}/v3/company/{realm}/preferences#x",
            f"https://{SANDBOX_HOST}/v3/company/{realm}/pre[f]erences",
            f"https://{SANDBOX_HOST}/v3/company/{realm}/{{preferences,query}}",
            f"https://{SANDBOX_HOST}/v3/company/{realm}/pref%65rences",
            "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
            "https://appcenter.intuit.com/connect/oauth2",
            "https://developer.api.intuit.com/v2/oauth2/tokens/revoke",
            "https://accounts.platform.intuit.com/v1/openid_connect/userinfo",
            "https://ai-inc.quickbooks.intuit.com/v1/mcp",
            "https://developer.intuit.com/app/developer/playground",
            "https://c50.qbo.intuit.com/app/invoice",
            "https://api.intuit.com/v3/company/1/preferences",
            "https://qb.sbfinance.intuit.com/v4/payments",
            "file:///etc/passwd", "",
        ):
            with self.assertRaises(AssertionError, msg=url):
                classify(_request("--url-query", MINOR, url))
        for tail in ((*_READ, _READ[-1]), ("--url", "https://evil.example.com/", *_READ)):
            with self.assertRaises(AssertionError, msg=tail):
                classify(_request(*tail))

    def test_argument_limits(self) -> None:
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify(_request(*(["-q"] * MAX_ARGUMENTS), *_READ))
        prefix, suffix = "/Users/", f"/.config/brane-quickbooks/sandbox-{ALICE_REALM}.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = (*_HEAD[:CONFIG_INDEX], config, *_HEAD[CONFIG_INDEX + 1 :], *_READ)
            if accepted:
                self.assertEqual(classify(arguments), "READ")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The argument count cap is a margin: the longest form has 29 arguments.
        lengths = {form: len(request(form)) for form in FORMS}
        self.assertEqual(max(lengths.values()), 29)
        self.assertLess(29, MAX_ARGUMENTS)
        self.assertEqual(len(PREFIX), 18)
        layers = (
            (("CURL_HOME=/tmp", *_HEAD, *_READ), "environment assignment"),
            (_request("NAME=value", *_READ), "environment assignment"),
            (_request(*_READ[:2], "--url-query", "qbo_session=1", _READ[-1]), "helper"),
            (("/usr/bin/python3", *_HEAD[1:], *_READ), "python"),
            (("curl", *_HEAD[1:], *_READ), "absolute path"),
            (("/tmp/curl", *_HEAD[1:], *_READ), "other accounts or removable disks"),
            ((*_HEAD[:3], "=all", *_HEAD[4:], *_READ), "exact fixed prefix"),
            ((*PREFIX[:CONFIG_INDEX], "/tmp/x.curl", *PREFIX[CONFIG_INDEX + 1 :], *_READ),
             "home folder"),
            (("/usr/bin/curl", *PREFIX[1:], *_READ), "placeholder"),
            (_request("-v", *_READ), "the tail is --url-query pairs"),
            (_request("--url-query", "x=1", _READ[-1]), "one documented sequence"),
            (_request("--url-query", "query=x", "--url-query", "minorversion=7", _READ[-1]),
             "is exactly minorversion=75"),
            (_request(*_WRITE, _BASE + "estimate"), "goes with a write"),
            (_request("--url-query", MINOR, "https://evil.example/v3/company/1/x"),
             "host and realm"),
            (_request("--url-query", MINOR, _BASE + "a?b"), "never holds"),
            (_request("--url-query", MINOR, _BASE + "employee/1"), "documented read routes"),
            (_request("--url-query", "query=" + _LIST, "--url-query", MINOR, _BASE + "preferences"),
             "query route"),
            (_request(*_WRITE, "--json", _UPDATE, _BASE + "invoice"), "estimate route"),
            (_request("--url-query", "requestid=X", "--url-query", MINOR, "--json", _UPDATE,
                      _BASE + "estimate"), "lower-case UUID"),
            (_request(*_WRITE, "--json", "[]", _BASE + "estimate"), "starts with"),
        )
        for arguments, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # Each tail of SKILL.md is accepted as its own form only.
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)


if __name__ == "__main__":
    unittest.main()
