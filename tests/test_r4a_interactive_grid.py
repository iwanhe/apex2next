"""R4a: read-only Interactive Grids, from the export (create_interactive_grid + PRIMARY report) to a generated region."""
import json
from pathlib import Path

from apex2next_extractor.page_inventory import build_page_inventory
from apex2next_schema_analyzer.app_generator import Inputs, default_map, generate

PAGE = """begin
wwv_flow_imp_page.create_page(
 p_id=>3
,p_name=>'Staff'
,p_alias=>'STAFF'
,p_step_title=>'Staff'
);
wwv_flow_imp_page.create_page_plug(
 p_id=>wwv_flow_imp.id(300)
,p_plug_name=>'Staff Grid'
,p_query_type=>'SQL'
,p_plug_source=>'select empno, ename, sal, deptno from emp'
,p_plug_source_type=>'NATIVE_IG'
);
wwv_flow_imp_page.create_region_column(
 p_id=>wwv_flow_imp.id(301)
,p_name=>'EMPNO'
,p_source_type=>'DB_COLUMN'
,p_source_expression=>'EMPNO'
,p_data_type=>'NUMBER'
,p_item_type=>'NATIVE_HIDDEN'
,p_display_sequence=>10
,p_is_primary_key=>true
);
wwv_flow_imp_page.create_region_column(
 p_id=>wwv_flow_imp.id(302)
,p_name=>'ENAME'
,p_source_type=>'DB_COLUMN'
,p_source_expression=>'ENAME'
,p_data_type=>'VARCHAR2'
,p_item_type=>'NATIVE_TEXT_FIELD'
,p_heading=>'Name'
,p_display_sequence=>20
,p_value_alignment=>'LEFT'
);
wwv_flow_imp_page.create_region_column(
 p_id=>wwv_flow_imp.id(303)
,p_name=>'SAL'
,p_source_type=>'DB_COLUMN'
,p_source_expression=>'SAL'
,p_data_type=>'NUMBER'
,p_item_type=>'NATIVE_NUMBER_FIELD'
,p_heading=>'Salary'
,p_format_mask=>'FML999G999G999G999G990D00'
,p_display_sequence=>30
);
wwv_flow_imp_page.create_region_column(
 p_id=>wwv_flow_imp.id(304)
,p_name=>'DEPTNO'
,p_source_type=>'DB_COLUMN'
,p_source_expression=>'DEPTNO'
,p_data_type=>'NUMBER'
,p_item_type=>'__DEPT_ITEM__'
,p_heading=>'Department'
,p_display_sequence=>40
);
wwv_flow_imp_page.create_region_column(
 p_id=>wwv_flow_imp.id(305)
,p_name=>'APEX$ROW_SELECTOR'
,p_item_type=>'NATIVE_ROW_SELECTOR'
,p_display_sequence=>5
);
wwv_flow_imp_page.create_interactive_grid(
 p_id=>wwv_flow_imp.id(310)
,p_internal_uid=>310
,p_is_editable=>__EDITABLE__
,p_show_toolbar=>true
,p_pagination_type=>'SCROLL'
,p_enable_download=>true
);
wwv_flow_imp_page.create_ig_report(
 p_id=>wwv_flow_imp.id(320)
,p_interactive_grid_id=>wwv_flow_imp.id(310)
,p_type=>'PRIMARY'
,p_default_view=>'GRID'
);
wwv_flow_imp_page.create_ig_report_view(
 p_id=>wwv_flow_imp.id(330)
,p_report_id=>wwv_flow_imp.id(320)
,p_view_type=>'GRID'
);
wwv_flow_imp_page.create_ig_report_column(
 p_id=>wwv_flow_imp.id(341)
,p_view_id=>wwv_flow_imp.id(330)
,p_display_seq=>2
,p_column_id=>wwv_flow_imp.id(302)
,p_is_visible=>true
,p_sort_order=>2
,p_sort_direction=>'ASC'
);
wwv_flow_imp_page.create_ig_report_column(
 p_id=>wwv_flow_imp.id(342)
,p_view_id=>wwv_flow_imp.id(330)
,p_display_seq=>1
,p_column_id=>wwv_flow_imp.id(303)
,p_is_visible=>true
,p_sort_order=>1
,p_sort_direction=>'DESC'
);
wwv_flow_imp_page.create_ig_report_column(
 p_id=>wwv_flow_imp.id(343)
,p_view_id=>wwv_flow_imp.id(330)
,p_display_seq=>3
,p_column_id=>wwv_flow_imp.id(304)
,p_is_visible=>__DEPT_VISIBLE__
);
end;
/
"""


def _inventory(editable="false", dept_item="NATIVE_NUMBER_FIELD", dept_visible="true"):
    text = (PAGE.replace("__EDITABLE__", editable).replace("__DEPT_ITEM__", dept_item)
            .replace("__DEPT_VISIBLE__", dept_visible))
    return build_page_inventory({"application/pages/page_00003.sql": text})


def _app(tmp_path: Path, inventory: dict, *, with_map: bool = True) -> Path:
    inventory = {**inventory, "application": {"name": "Demo"}, "authorizations": [], "navigation": [],
                 "navigationBar": [], "breadcrumbs": [], "lovs": [], "lists": []}
    plan = {"targetSchema": "app", "functionMappings": [], "views": [],
            "tables": [{"name": "EMP", "targetName": "emp", "emit": True,
                        "constraints": [{"kind": "PRIMARY KEY", "columns": ["EMPNO"]}],
                        "columns": [{"name": c, "targetName": c.lower(), "targetType": t, "typeFamily": f}
                                    for c, t, f in (("EMPNO", "bigint", "integer"), ("ENAME", "varchar(10)", "text"),
                                                    ("SAL", "numeric(7,2)", "numeric"), ("DEPTNO", "bigint", "integer"))]}]}
    (tmp_path / "ui").mkdir(exist_ok=True)
    (tmp_path / "db").mkdir(exist_ok=True)
    (tmp_path / "ui/apex-page-inventory.json").write_text(json.dumps(inventory), encoding="utf-8")
    (tmp_path / "db/schema-plan.json").write_text(json.dumps(plan), encoding="utf-8")
    if with_map:
        (tmp_path / "ui/app-map.json").write_text(json.dumps(default_map(Inputs(tmp_path))), encoding="utf-8")
    return tmp_path


def _region(report, name="Staff Grid"):
    return next(r for r in report["regions"] if r["region"] == name)


def test_inventory_reads_editability_and_the_primary_report():
    inv = _inventory()
    comps = {c["key"]: c for c in inv["pages"][0]["components"]}
    assert comps["P3:IG:Staff Grid"]["props"]["is_editable"] is False
    sal = comps["P3:REGION_COLUMN:Staff Grid.SAL"]["props"]
    assert sal["heading"] == "Salary" and sal["report_sort_order"] == 1 and sal["report_sort_direction"] == "DESC"
    assert sal["report_display_seq"] == 1 and sal["format_mask"] == "FML999G999G999G999G990D00"
    assert comps["P3:REGION_COLUMN:Staff Grid.EMPNO"]["props"]["item_type"] == "NATIVE_HIDDEN"


def test_read_only_grid_is_generated_like_an_interactive_report(tmp_path):
    files, report = generate(_app(tmp_path, _inventory()))
    region = _region(report)
    assert region["status"] == "GENERATED" and "GEN028" in region["findings"]
    ts = files["apps/api/src/pages/app-sources.generated.ts"]
    assert "kind: 'IG'" in ts and "select: ['empno', 'ename', 'sal', 'deptno']," in ts
    assert "{ name: 'empno', type: 'NUMBER', hidden: true, label: null," in ts
    assert "{ name: 'sal', type: 'NUMBER', hidden: false, label: 'Salary', format: 'FML999G999G999G999G990D00'," in ts
    assert "sort: [{ column: 'sal', dir: 'DESC' }, { column: 'ename', dir: 'ASC' }]," in ts
    assert "searchable: true, sortable: true, rowsPerPage: 50," in ts
    page = next(p for p in report["pages"] if p["id"] == 3)
    assert page["pattern"] == "COMPOSED" and page["status"] == "GENERATED"
    tsx = next(body for rel, body in files.items() if rel.endswith("page.tsx") and "pageId={3}" in body)
    assert "<IrRegion" in tsx and "detailLink" not in tsx


def test_editable_grid_and_lov_columns_stay_manual(tmp_path):
    _, report = generate(_app(tmp_path, _inventory(editable="true")))
    assert _region(report)["status"] == "MANUAL" and _region(report)["findings"] == ["GEN026"]
    lov = tmp_path / "lov"
    lov.mkdir()
    _, report = generate(_app(lov, _inventory(dept_item="NATIVE_SELECT_LIST")))
    assert _region(report)["findings"] == ["GEN027"]
    hidden = tmp_path / "hidden"
    hidden.mkdir()
    _, report = generate(_app(hidden, _inventory(dept_item="NATIVE_SELECT_LIST", dept_visible="false")))
    assert _region(report)["status"] == "GENERATED"  # a hidden LOV column is not shown, so it does not matter


def test_a_reviewed_map_without_the_region_key_is_a_finding_not_a_crash(tmp_path):
    app = _app(tmp_path, _inventory())
    m = json.loads((app / "ui/app-map.json").read_text())
    m["regions"].pop("3:Staff Grid")
    (app / "ui/app-map.json").write_text(json.dumps(m))
    _, report = generate(app)
    assert _region(report)["findings"] == ["GEN029"]
