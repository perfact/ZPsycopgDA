# test reset of transaction in successive getcursor() calls
#
# issue #142 <http://psycopg.lighthouseapp.com/projects/62710/tickets/142>

import unittest

import testconfig

from Products.ZPsycopgDA.db import DB


class TransactionResetTests(unittest.TestCase):
    def test_issue_142(self):
        conn = DB(testconfig.dsn, tilevel=2, typecasts={})
        conn.open()
        try:
            cur1 = conn.getcursor()
            cur1.execute("create table test142(id integer)")
            cur1.close()
            cur2 = conn.getcursor()
            cur2.execute("insert into test142 values (1)")
            cur2.close()
            cur3 = conn.getcursor()
            cur3.execute("select * from test142")
            self.assertEqual(cur3.fetchone(), (1,))
            cur3.close()
        finally:
            conn.close()


class ColumnsTests(unittest.TestCase):
    def test_columns_quotes_table_name(self):
        # A table name is quoted as an identifier and cannot inject SQL
        conn = DB(testconfig.dsn, tilevel=2, typecasts={})
        conn.open()
        try:
            cur = conn.getcursor()
            cur.execute('create table "odd""name"(id integer, txt text)')
            cur.close()
            cols = conn.columns('odd"name')
            self.assertEqual([c["name"] for c in cols], ["id", "txt"])
            self.assertEqual(conn.columns('x" where 1=0; drop table "y'), ())
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
