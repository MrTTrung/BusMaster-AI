"""Tests for scripts/nginx_log_policy.py (TASK 28C, review findings R2 and R3).

Run from the repository root (standard library only):
    backend\\.venv\\Scripts\\python.exe -m unittest discover -s scripts/tests -v
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))

import nginx_log_policy as nlp  # noqa: E402


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


TEMPLATE = read("deploy/nginx/templates/default.conf.template")
PROXY_MAIN = read("deploy/nginx/nginx.conf")
SPA = read("frontend/docker/nginx-spa.conf")


def loc_problems(text):
    return nlp.location_error_log_problems(nlp.parse(text))


def fmt_problems(text):
    return nlp.log_format_problems(nlp.parse(text))[1]


def mutate(text, old, new, count=1):
    assert text.count(old) >= count, f"mutation anchor not found: {old!r}"
    return text.replace(old, new, count)


class ParserTests(unittest.TestCase):
    def test_comment_is_not_a_directive(self):
        tree = nlp.parse("location / { # error_log /dev/stderr crit;\n return 404; }")
        self.assertEqual([d.name for d in tree[0].children], ["return"])

    def test_hash_inside_quotes_is_not_a_comment(self):
        tree = nlp.parse('add_header X "a # b"; return 200;')
        self.assertEqual(tree[0].args, ["X", "a # b"])
        self.assertEqual(tree[1].name, "return")

    def test_template_variables_with_braces(self):
        tree = nlp.parse("server { server_name ${DOMAIN}; location / { return 301 https://${DOMAIN}$request_uri; } }")
        loc = tree[0].children[1]
        self.assertEqual(loc.children[0].args, ["301", "https://${DOMAIN}$request_uri"])

    def test_unbalanced_braces_raise(self):
        with self.assertRaises(nlp.ParseError):
            nlp.parse("server { location / { return 404; }")
        with self.assertRaises(nlp.ParseError):
            nlp.parse("return 404; }")

    def test_real_files_parse(self):
        for text in (TEMPLATE, PROXY_MAIN, SPA):
            self.assertTrue(nlp.parse(text))


class ErrorLogRuleR2(unittest.TestCase):
    # positive cases
    def test_real_template_passes(self):
        n, probs = loc_problems(TEMPLATE)
        self.assertGreaterEqual(n, 8)
        self.assertEqual(probs, [])

    def test_real_spa_passes(self):
        n, probs = loc_problems(SPA)
        self.assertGreaterEqual(n, 5)
        self.assertEqual(probs, [])

    def test_reformatted_directive_is_recognised(self):
        text = "location / {\n\terror_log\n   /dev/stderr\n\tcrit ;\n return 404;\n}"
        self.assertEqual(loc_problems(text)[1], [])

    def test_quoted_arguments_are_recognised(self):
        self.assertEqual(loc_problems('location / { error_log "/dev/stderr" "crit"; }')[1], [])

    def test_higher_levels_are_accepted(self):
        for level in ("alert", "emerg"):
            self.assertEqual(loc_problems(f"location / {{ error_log /dev/stderr {level}; }}")[1], [], level)

    # negative cases
    def test_commented_out_directive_fails(self):
        probs = loc_problems("location / {\n    # error_log /dev/stderr crit;\n    return 404;\n}")[1]
        self.assertTrue(any("no error_log" in p for p in probs), probs)

    def test_trailing_comment_mentioning_crit_does_not_count(self):
        probs = loc_problems("location / { return 404; } # error_log /dev/stderr crit;")[1]
        self.assertTrue(probs)

    def test_lower_level_fails(self):
        for level in ("warn", "error", "notice", "info", "debug"):
            probs = loc_problems(f"location / {{ error_log /dev/stderr {level}; }}")[1]
            self.assertTrue(any(f"'{level}'" in p for p in probs), (level, probs))

    def test_missing_level_means_error_and_fails(self):
        probs = loc_problems("location / { error_log /dev/stderr; }")[1]
        self.assertTrue(any("'error'" in p for p in probs), probs)

    def test_extra_warn_next_to_crit_fails(self):
        probs = loc_problems("location / { error_log /dev/stderr crit; error_log /dev/stderr warn; }")[1]
        self.assertTrue(any("2 error_log" in p for p in probs), probs)
        self.assertTrue(any("'warn'" in p for p in probs), probs)

    def test_two_crit_directives_are_flagged_as_contradictory(self):
        probs = loc_problems("location / { error_log /dev/stderr crit; error_log /tmp/x.log crit; }")[1]
        self.assertTrue(any("2 error_log" in p for p in probs), probs)

    def test_new_location_without_isolation_fails(self):
        text = mutate(TEMPLATE, "    location = /docs {", "    location /extra/ {\n        proxy_pass http://backend:8000;\n    }\n    location = /docs {")
        probs = loc_problems(text)[1]
        self.assertTrue(any("location /extra/" in p and "no error_log" in p for p in probs), probs)

    def test_nested_location_without_isolation_fails(self):
        text = "location /a/ { error_log /dev/stderr crit; location /a/b/ { return 404; } }"
        probs = loc_problems(text)[1]
        self.assertTrue(any("location /a/b/" in p for p in probs), probs)

    def test_server_level_error_log_is_not_counted_for_a_location(self):
        probs = loc_problems("server { error_log /dev/stderr crit; location / { return 404; } }")[1]
        self.assertTrue(any("no error_log" in p for p in probs), probs)

    # negative controls on the real files (each must be detected)
    def test_control_comment_out_in_real_template(self):
        text = mutate(TEMPLATE, "        error_log /dev/stderr crit;\n        return 404;", "        # error_log /dev/stderr crit;\n        return 404;")
        self.assertTrue(loc_problems(text)[1])

    def test_control_warn_in_real_template_redirect(self):
        text = mutate(TEMPLATE, "        error_log /dev/stderr crit;\n        return 301", "        error_log /dev/stderr warn;\n        return 301")
        self.assertTrue(any("'warn'" in p for p in loc_problems(text)[1]))

    def test_control_extra_line_in_real_spa(self):
        text = mutate(SPA, "    location @spa {\n        error_log /dev/stderr crit;", "    location @spa {\n        error_log /dev/stderr crit;\n        error_log /dev/stderr notice;")
        self.assertTrue(loc_problems(text)[1])

    def test_control_removed_from_every_real_location(self):
        n, probs = loc_problems(TEMPLATE.replace("error_log /dev/stderr crit;", ""))
        self.assertEqual(len([p for p in probs if "no error_log" in p]), n)


class LogFormatRuleR3(unittest.TestCase):
    BANNED = ("$request", "$request_uri", "$args", "$query_string", "$arg_phone",
              "$http_referer", "$request_body", "$http_cookie", "$cookie_session",
              "$http_authorization", "$is_args")

    # positive cases
    def test_real_formats_pass(self):
        self.assertEqual(fmt_problems(PROXY_MAIN), [])
        self.assertEqual(fmt_problems(SPA), [])

    def test_similar_safe_names_pass(self):
        text = "log_format f '$request_method $request_time $request_length $uri $upstream_status $http_user_agent';"
        self.assertEqual(fmt_problems(text), [])

    def test_upstream_status_is_present_in_proxy_format(self):
        formats, _ = nlp.log_format_problems(nlp.parse(PROXY_MAIN))
        self.assertIn("upstream_status", formats["main_noquery"])

    # negative cases
    def test_each_banned_variable_fails(self):
        for var in self.BANNED:
            probs = fmt_problems(f"log_format f '$remote_addr {var} $status';")
            self.assertTrue(probs, var)

    def test_braced_form_fails(self):
        self.assertTrue(fmt_problems("log_format f '${request_uri}';"))
        self.assertTrue(fmt_problems("log_format f '${http_referer}x';"))

    def test_adjacent_to_other_text_fails(self):
        self.assertTrue(fmt_problems("log_format f '$uri?$args';"))
        self.assertTrue(fmt_problems("log_format f '\"$http_referer\"';"))

    def test_upper_and_mixed_case_names_fail(self):
        # TASK 28D finding D1: Nginx variable names are case-insensitive.
        for var in ("$REQUEST_URI", "$Http_Referer", "${ARGS}", "$Arg_Phone", "$COOKIE_x", "$Request"):
            self.assertTrue(fmt_problems(f"log_format f '$remote_addr {var}';"), var)

    def test_upper_case_upstream_status_is_recognised(self):
        formats, _ = nlp.log_format_problems(nlp.parse("log_format f '$UPSTREAM_STATUS';"))
        self.assertIn("upstream_status", formats["f"])

    def test_in_a_later_string_of_a_multi_line_format_fails(self):
        self.assertTrue(fmt_problems("log_format f '$remote_addr '\n    '$status '\n    \"$request_body\";"))

    def test_escape_parameter_is_not_a_format_string(self):
        self.assertEqual(fmt_problems("log_format f escape=json '$uri $status';"), [])
        self.assertTrue(fmt_problems("log_format f escape=json '$uri $request';"))

    def test_commented_format_line_is_ignored(self):
        text = "log_format f '$uri $status'\n  # '$request'\n  ;"
        self.assertEqual(fmt_problems(text), [])

    # access_log rule
    def test_access_log_without_format_falls_back_to_combined_and_fails(self):
        tree = nlp.parse("log_format ok '$uri'; server { access_log /dev/stdout; }")
        formats, _ = nlp.log_format_problems(tree)
        probs = nlp.access_log_problems(tree, formats)
        self.assertTrue(any("combined" in p for p in probs), probs)

    def test_access_log_with_unsafe_or_undefined_format_fails(self):
        tree = nlp.parse("log_format bad '$request'; server { access_log /dev/stdout bad; access_log /x main; }")
        formats, _ = nlp.log_format_problems(tree)
        probs = nlp.access_log_problems(tree, formats)
        self.assertEqual(len(probs), 2, probs)

    def test_access_log_off_passes(self):
        tree = nlp.parse("server { access_log off; }")
        self.assertEqual(nlp.access_log_problems(tree, {}), [])

    def test_real_access_logs_pass(self):
        proxy = nlp.parse(PROXY_MAIN) + nlp.parse(TEMPLATE)
        formats, _ = nlp.log_format_problems(proxy)
        self.assertEqual(nlp.access_log_problems(proxy, formats), [])
        spa = nlp.parse(SPA)
        formats, _ = nlp.log_format_problems(spa)
        self.assertEqual(nlp.access_log_problems(spa, formats), [])
        self.assertEqual(nlp.servers_without_access_log(spa), [])

    # negative controls on the real files
    def test_control_referer_added_to_real_proxy_format(self):
        text = mutate(PROXY_MAIN, '"$http_user_agent" ', '"$http_user_agent" "$http_referer" ')
        self.assertTrue(fmt_problems(text))

    def test_control_request_body_added_to_real_proxy_format(self):
        text = mutate(PROXY_MAIN, '"$http_user_agent" ', '"$http_user_agent" "$request_body" ')
        self.assertTrue(fmt_problems(text))

    def test_control_request_uri_in_real_spa_format(self):
        text = mutate(SPA, '"$request_method $uri $server_protocol"', '"$request_method $request_uri $server_protocol"')
        self.assertTrue(fmt_problems(text))

    def test_control_spa_access_log_removed(self):
        text = mutate(SPA, "    access_log /dev/stdout spa_noquery;\n", "")
        self.assertTrue(nlp.servers_without_access_log(nlp.parse(text)))

    def test_control_upstream_status_removed(self):
        text = mutate(PROXY_MAIN, "us=$upstream_status ", "")
        formats, _ = nlp.log_format_problems(nlp.parse(text))
        self.assertNotIn("upstream_status", formats["main_noquery"])


if __name__ == "__main__":
    unittest.main()
