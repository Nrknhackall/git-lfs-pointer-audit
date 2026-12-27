import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lfs_pointer_audit import VERSION, audit, main


OID = "a" * 64


def pointer(extra=""):
    extension = f"{extra}\n" if extra else ""
    return f"version {VERSION}\n{extension}oid sha256:{OID}\nsize 42\n".encode()


class LFSPointerAuditTests(unittest.TestCase):
    def test_empty_file_is_valid_empty_lfs_object(self):
        self.assertEqual(audit(b""), ({}, []))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty"
            path.write_bytes(b"")
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path), "--json"]), 0)
                report = json.loads("".join(call.args[0] for call in output.write.call_args_list))
            self.assertTrue(report["valid"])
            self.assertEqual(report["pointer"], {"version": None, "oid": None, "size": None, "extraKeys": []})
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path)]), 0)
                message = "".join(call.args[0] for call in output.write.call_args_list)
            self.assertIn("valid Git LFS empty object", message)

    def test_valid_pointer(self):
        fields, errors = audit(pointer())
        self.assertEqual(errors, [])
        self.assertEqual(fields["size"], "42")

    def test_valid_sorted_extension_key(self):
        self.assertEqual(audit(pointer("ext-0-name value"))[1], [])

    def test_missing_newline_and_bad_oid_size(self):
        raw = f"version {VERSION}\noid sha256:BAD\nsize -1".encode()
        errors = audit(raw)[1]
        self.assertTrue(any("newline" in e for e in errors))
        self.assertTrue(any("oid" in e for e in errors))
        self.assertTrue(any("size" in e for e in errors))

    def test_duplicate_and_unsorted_keys(self):
        raw = f"version {VERSION}\nsize 1\noid sha256:{OID}\nsize 1\n".encode()
        errors = audit(raw)[1]
        self.assertTrue(any("duplicate" in e for e in errors))
        self.assertTrue(any("sorted" in e for e in errors))

    def test_invalid_spacing_crlf_and_size_limit(self):
        self.assertTrue(any("exactly one space" in e for e in audit(f"version  {VERSION}\n".encode())[1]))
        self.assertTrue(any("LF" in e for e in audit(pointer().replace(b"\n", b"\r\n"))[1]))
        self.assertTrue(any("1024" in e for e in audit(pointer("ext-0-x " + "z" * 980))[1]))

    def test_unicode_line_separators_are_not_pointer_delimiters(self):
        separators = ("\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")
        for separator in separators:
            raw = f"version {VERSION}\next-0-name value{separator}oid sha256:{OID}\nsize 42\n".encode()
            with self.subTest(separator=repr(separator)):
                self.assertTrue(any("exactly one space" in error for error in audit(raw)[1]))

    def test_cli_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pointer"
            path.write_bytes(pointer())
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path), "--json"]), 0)
                self.assertTrue(json.loads("".join(call.args[0] for call in output.write.call_args_list))["valid"])
            self.assertEqual(main([str(Path(tmp) / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
