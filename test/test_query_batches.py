# test DB.query_batches, reading a result with a server-side cursor

import unittest

import psycopg2
import testconfig
import transaction

from Products.ZPsycopgDA.DA import Connection
from Products.ZPsycopgDA.db import DB


class QueryBatchesTests(unittest.TestCase):
    def setUp(self):
        self.db = DB(testconfig.dsn, tilevel=2, typecasts={})
        self.db.open()

    def tearDown(self):
        transaction.abort()
        self.db.close()

    def test_batches(self):
        items, batches = self.db.query_batches(
            "select i as num, 'x' || i as txt from generate_series(1, 2500) i",
            batch_size=1000,
        )
        self.assertEqual([i["name"] for i in items], ["num", "txt"])
        sizes = []
        rows = []
        for batch in batches:
            sizes.append(len(batch))
            rows.extend(batch)
        self.assertEqual(sizes, [1000, 1000, 500])
        self.assertEqual(rows[0], (1, "x1"))
        self.assertEqual(rows[-1], (2500, "x2500"))

    def test_exact_multiple(self):
        items, batches = self.db.query_batches(
            "select i from generate_series(1, 2000) i", batch_size=1000
        )
        self.assertEqual([len(b) for b in batches], [1000, 1000])

    def test_empty(self):
        items, batches = self.db.query_batches("select 1 as one where false")
        self.assertEqual([i["name"] for i in items], ["one"])
        self.assertEqual(list(batches), [[]])

    def test_query_data(self):
        items, batches = self.db.query_batches(
            "select %s::int as val", query_data=(5,)
        )
        self.assertEqual(list(batches), [[(5,)]])

    def test_other_queries_between_batches(self):
        # Lookups while consuming must work in the same transaction
        items, batches = self.db.query_batches(
            "select i from generate_series(1, 30) i", batch_size=10
        )
        count = 0
        for batch in batches:
            items2, res = self.db.query("select 1 as one")
            self.assertEqual(res, [(1,)])
            count += len(batch)
        self.assertEqual(count, 30)

    def test_error_taints(self):
        with self.assertRaises(psycopg2.Error):
            self.db.query_batches("select * from table_does_not_exist")
        with self.assertRaises(ValueError):
            self.db.query_batches("select 1")

    def test_early_close(self):
        items, batches = self.db.query_batches(
            "select i from generate_series(1, 100) i", batch_size=10
        )
        next(batches)
        batches.close()
        # Connection is still usable
        self.assertEqual(self.db.query("select 2")[1], [(2,)])

    def test_refuses_autocommit(self):
        db = DB(testconfig.dsn, tilevel=2, typecasts={}, autocommit=True)
        db.open()
        try:
            with self.assertRaises(ValueError):
                db.query_batches("select 1")
        finally:
            db.close()

    def test_refuses_multiple_statements(self):
        with self.assertRaises(ValueError):
            self.db.query_batches("select 1\0select 2")

    def test_usable_from_restricted_code(self):
        # Restricted code validates every item that is yielded by an
        # iterator it loops over. This is what happens for loops and
        # enumerate() in Python Scripts.
        from AccessControl.ZopeGuards import guarded_iter

        items, batches = self.db.query_batches(
            "select i from generate_series(1, 25) i", batch_size=10
        )
        sizes = [len(batch) for batch in guarded_iter(batches)]
        self.assertEqual(sizes, [10, 10, 5])

    def test_python_script(self):
        # Same constructs as used in real scripts: unpacking, storing the
        # batches in a dict, enumerate in a generator expression.
        from Products.PythonScripts.PythonScript import PythonScript

        body = (
            "names, bs = result\n"
            "sections = [{'batches': bs}]\n"
            "return list(\n"
            "    len(batch)\n"
            "    for section in sections\n"
            "    for idx, batch in enumerate(section['batches'])\n"
            ")\n"
        )
        script = PythonScript("test")
        script.ZPythonScript_edit("result", body)
        result = self.db.query_batches(
            "select i from generate_series(1, 25) i", batch_size=10
        )
        bindings = {
            "context": None,
            "container": None,
            "script": script,
            "traverse_subpath": [],
        }
        self.assertEqual(script._exec(bindings, (result,), {}), [10, 10, 5])

    def test_connection_security(self):
        # Callable from scripts for users with "Use Database Methods" only
        from AccessControl import Unauthorized
        from AccessControl.SecurityManagement import (
            newSecurityManager,
            noSecurityManager,
        )
        from AccessControl.users import UnrestrictedUser, nobody
        from OFS.Application import Application
        from Products.PythonScripts.PythonScript import PythonScript

        app = Application()
        app._setObject(
            "dbconn",
            Connection("dbconn", "", testconfig.dsn, True, check=False),
        )
        script = PythonScript("test")
        script.ZPythonScript_edit(
            "",
            (
                "names, batches = context.dbconn.query_batches(\n"
                "    'select 1', batch_size=10)\n"
                "return [len(batch) for batch in batches]\n"
            ),
        )
        bindings = {
            "context": app,
            "container": None,
            "script": script,
            "traverse_subpath": [],
        }
        try:
            manager = UnrestrictedUser("m", "", ["Manager"], [])
            newSecurityManager(None, manager)
            self.assertEqual(script._exec(bindings, (), {}), [1])
            newSecurityManager(None, nobody)
            with self.assertRaises(Unauthorized):
                script._exec(bindings, (), {})
        finally:
            noSecurityManager()

    def test_check_before_query_and_each_batch(self):
        calls = []
        items, batches = self.db.query_batches(
            "select i from generate_series(1, 25) i",
            batch_size=10,
            check=lambda: calls.append(1),
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual([len(b) for b in batches], [10, 10, 5])
        # before the query and before the second and third batch
        self.assertEqual(len(calls), 3)

    def test_check_stops_iteration(self):
        calls = []

        def check():
            calls.append(1)
            if len(calls) > 2:
                raise AssertionError("Connection closed by client")

        items, batches = self.db.query_batches(
            "select i from generate_series(1, 100) i",
            batch_size=10,
            check=check,
        )
        self.assertEqual(len(next(batches)), 10)
        self.assertEqual(len(next(batches)), 10)
        with self.assertRaises(AssertionError):
            next(batches)
        # The cursor is closed, the connection is still usable
        self.assertEqual(self.db.query("select 2")[1], [(2,)])

    def test_check_before_query(self):
        def check():
            raise AssertionError("Connection closed by client")

        with self.assertRaises(AssertionError):
            self.db.query_batches("select 1", check=check)

    def _connection(self, request):
        from OFS.Application import Application

        app = Application()
        app.REQUEST = request
        app._setObject(
            "dbconn",
            Connection("dbconn", "", testconfig.dsn, True, check=False),
        )
        return app.dbconn

    def test_connection_client_disconnected(self):
        class Request(dict):
            def check_client_disconnected(self):
                return True

        conn = self._connection(Request())
        with self.assertRaises(AssertionError):
            conn.query_batches("select 1")

    def test_connection_client_connected(self):
        class Request(dict):
            def check_client_disconnected(self):
                return False

        # Without the method, e.g. outside of a request, nothing is checked
        for request in (Request(), {}):
            conn = self._connection(request)
            items, batches = conn.query_batches("select 1")
            self.assertEqual(list(batches), [[(1,)]])

    def test_connection_url_comment(self):
        class Recorder:
            def query_batches(self, query, size, data, check=None):
                self.query = query
                return [], iter([[]])

        conn = self._connection({"URL": "http://host/a%20b\nc"})
        conn._v_database_connection = recorder = Recorder()
        conn.query_batches("select 1")
        self.assertEqual(
            recorder.query, "-- URL: http://host/a%20b c\nselect 1"
        )
        # With parameters, the percent signs have to be escaped
        conn.query_batches("select %s", query_data=(5,))
        self.assertEqual(
            recorder.query, "-- URL: http://host/a%%20b c\nselect %s"
        )

    def test_connection_url_comment_executes(self):
        conn = self._connection({"URL": "http://host/a%20b"})
        items, batches = conn.query_batches("select %s::int", query_data=(5,))
        self.assertEqual(list(batches), [[(5,)]])
        items, batches = conn.query_batches("select 1")
        self.assertEqual(list(batches), [[(1,)]])

    def test_not_publishable(self):
        # Objects without docstring are not published by ZPublisher
        self.assertFalse(Connection.query_batches.__doc__)


if __name__ == "__main__":
    unittest.main()
