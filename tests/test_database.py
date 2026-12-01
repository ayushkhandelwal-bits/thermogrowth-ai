import pandas as pd
import pytest
from sqlalchemy import inspect

from src import data_validation as dv


def test_tables_populated(temp_db):
    for t in temp_db.TABLE_ORDER:
        assert temp_db.count_rows(t) > 0, t


def test_foreign_keys_enforced(temp_db):
    from sqlalchemy import text

    with pytest.raises(Exception):
        with temp_db.get_engine().begin() as conn:
            conn.execute(text("INSERT INTO quotations(quotation_id, opportunity_id) VALUES ('QX','NOPE')"))


def test_update_whitelist_and_version_bump(temp_db):
    v0 = temp_db.get_version()
    lid = temp_db.read_table("leads").lead_id.iloc[0]
    temp_db.update_record("leads", "lead_id", lid, {"qualification_status": "Pending"})
    assert temp_db.read_table("leads").set_index("lead_id").qualification_status[lid] == "Pending"
    assert temp_db.get_version() != v0
    with pytest.raises(ValueError):
        temp_db.update_record("leads", "lead_id", lid, {"estimated_value": 1})


def test_readonly_query_blocks_writes(temp_db):
    assert len(temp_db.readonly_query("SELECT * FROM customers")) > 0
    for bad in ["DELETE FROM customers", "SELECT 1; DROP TABLE customers", "UPDATE leads SET lead_score=0"]:
        with pytest.raises(ValueError):
            temp_db.readonly_query(bad)


def test_scenario_crud(temp_db):
    temp_db.save_scenario("t1", {"a": 1})
    temp_db.rename_scenario("t1", "t2")
    assert temp_db.load_scenario("t2") == {"a": 1}
    temp_db.delete_scenario("t2")
    assert temp_db.load_scenario("t2") is None


def test_upload_validation(temp_db):
    tables = temp_db.read_all()
    cols = [c["name"] for c in inspect(temp_db.get_engine()).get_columns("leads")]
    bad = pd.DataFrame([{"lead_id": "LNEW1", "customer_id": "NOT_A_CUSTOMER", "product_id": "TS-001", "enquiry_date": "2026-01-01"}])
    assert dv.validate_upload("leads", bad, tables, cols, "append")
    good = bad.assign(customer_id=tables["customers"].customer_id.iloc[0])
    assert dv.validate_upload("leads", good, tables, cols, "append") == []


def test_interaction_insert_reflected(temp_db):
    n0 = temp_db.count_rows("customer_interactions")
    c = temp_db.read_table("customers").customer_id.iloc[0]
    temp_db.insert_interaction(dict(customer_id=c, lead_id=None, opportunity_id=None, salesperson_id="SP001", interaction_date="2026-11-30",
                                    interaction_type="Phone call", discussion_topic="test", outcome="Positive", next_action="x", followup_date="2026-12-05"))
    assert temp_db.count_rows("customer_interactions") == n0 + 1
