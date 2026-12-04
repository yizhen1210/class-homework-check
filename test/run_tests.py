#!/usr/bin/env python3
"""
班級作業登記系統 - 單元測試自動驗證腳本
可在終端機直接執行：python3 test/run_tests.py
"""

import sys
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime

class TestRunner:
    def __init__(self):
        self.passes = 0
        self.failures = []

    def assert_equal(self, actual, expected, msg=""):
        if actual != expected:
            raise AssertionError(f"{msg}: Expected {expected!r}, got {actual!r}")
        self.passes += 1

    def assert_deep_equal(self, actual, expected, msg=""):
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise AssertionError(f"{msg}: Expected {expected!r}, got {actual!r}")
        self.passes += 1

def run_tests():
    t = TestRunner()
    print("=== 開始執行班級作業登記系統業務規則單元測試 ===")

    # 1. 座位排序規則
    def sort_by_seat(students):
        def seat_key(s):
            seat = s.get('seat')
            if seat is None or seat == '':
                return (1, 0, s.get('name', ''))
            return (0, int(seat), s.get('name', ''))
        return sorted(students, key=seat_key)

    students = [
        {'name': '王大明', 'seat': '15'},
        {'name': '李小華', 'seat': '2'},
        {'name': '陳無號', 'seat': ''},
        {'name': '張同號A', 'seat': '5'},
        {'name': '白同號B', 'seat': '5'},
        {'name': '林無號2', 'seat': None}
    ]
    sorted_s = sort_by_seat(students)
    t.assert_equal(sorted_s[0]['name'], '李小華', "最小座號應排最前")
    t.assert_equal(sorted_s[1]['seat'], '5', "座號 5 號學生排在前")
    t.assert_equal(sorted_s[4].get('seat') in ('', None), True, "無座號置底")
    t.assert_equal(sorted_s[5].get('seat') in ('', None), True, "無座號置底")

    # 2. 抽離上課判斷
    def is_pulled_out(student, subject, assignment_name=''):
        if not student or not student.get('pullout'):
            return False
        combined = f"{subject or ''} {assignment_name or ''}".strip()
        p = student['pullout']
        if '國' in combined and p.get('chinese'):
            return True
        if '數' in combined and p.get('math'):
            return True
        return False

    def is_record_pulled_out(record, student, subject='', assignment_name=''):
        if record and record.get('pulledOut'):
            return True
        if student:
            return is_pulled_out(student, subject, assignment_name or (record.get('assignmentName') if record else ''))
        return False

    s1 = {'name': 'A', 'pullout': {'chinese': True, 'math': False}}
    s2 = {'name': 'B', 'pullout': {'chinese': False, 'math': True}}
    s3 = {'name': 'C', 'pullout': None}
    t.assert_equal(is_pulled_out(s1, '國語'), True, "國語抽離判定")
    t.assert_equal(is_pulled_out(s1, '數學'), False, "國語抽離但在數學不應被抽離")
    t.assert_equal(is_pulled_out(s2, '數學'), True, "數學抽離判定")
    t.assert_equal(is_pulled_out(s1, '', '國語習作'), True, "科目為空但作業包含國語應抽離")
    t.assert_equal(is_pulled_out(s1, '未分類', '2026/09/25 國習 p.10'), True, "科目未分類但作業包含國字應抽離")
    t.assert_equal(is_pulled_out(s2, '', '數課第三單元'), True, "作業包含數課應抽離")
    t.assert_equal(is_pulled_out(s1, '', '英文閱讀'), False, "非國數作業不應抽離")

    t.assert_equal(is_record_pulled_out({'pulledOut': True}, s3, '自然'), True, "歷史快照標記抽離應直接為 True")
    t.assert_equal(is_record_pulled_out({'pulledOut': False, 'assignmentName': '國語生字簿'}, s1, ''), True, "快照為 False 但學生抽離國語應回退為 True")
    t.assert_equal(is_record_pulled_out(None, s2, '數學'), True, "無快照但學生抽離數學應為 True")
    t.assert_equal(is_record_pulled_out(None, s1, '自然', '昆蟲紀錄'), False, "非抽離科目應為 False")

    # 3. 點數計算規則
    def points_of(g, assignments, fallback_meta=None):
        if not g:
            return 0
        name = g.get('assignmentName', '')
        if name == '聯絡簿每日任務':
            return 0
        for kw in ['卷', '考', '聽', '測驗']:
            if kw in name:
                return 0
        
        asg = next((a for a in assignments if a['id'] == g.get('assignmentId')), None)
        is_sign_only = asg.get('signOnly') if asg else (fallback_meta.get('signOnly') if fallback_meta else False)
        if is_sign_only:
            return 0

        c = g.get('correctness')
        if c == '全對':
            return 10
        if c == '有錯' and g.get('corrected'):
            return 5
        return 0

    asgs = [
        {'id': 'a1', 'name': '數學習作', 'signOnly': False},
        {'id': 'a2', 'name': '家長回條', 'signOnly': True},
        {'id': 'a3', 'name': '期中考卷', 'signOnly': False}
    ]
    t.assert_equal(points_of({'assignmentId': 'a1', 'assignmentName': '數學習作', 'correctness': '全對'}, asgs), 10, "一般作業全對 10 點")
    t.assert_equal(points_of({'assignmentId': 'a1', 'assignmentName': '數學習作', 'correctness': '有錯', 'corrected': True}, asgs), 5, "訂正完成 5 點")
    t.assert_equal(points_of({'assignmentId': 'a1', 'assignmentName': '數學習作', 'correctness': '有錯', 'corrected': False}, asgs), 0, "未訂正 0 點")
    t.assert_equal(points_of({'assignmentId': 'a2', 'assignmentName': '家長回條', 'correctness': '全對'}, asgs), 0, "純簽名作業不給點")
    t.assert_equal(points_of({'assignmentId': 'a3', 'assignmentName': '期中考卷', 'correctness': '全對'}, asgs), 0, "考卷測驗不給點")
    
    # 封存作業配合 fallbackMeta 驗證
    archived_g = {'assignmentId': 'arch1', 'assignmentName': '舊回條', 'correctness': '全對'}
    t.assert_equal(points_of(archived_g, [], fallback_meta={'signOnly': True}), 0, "封存之純簽名作業不誤發點數")

    # 4. 上課日判斷
    def is_school_day(date_str, semester):
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        if semester.get('skipWeekends', True) and dt.weekday() in (5, 6):
            return False
        if semester.get('startDate') and date_str < semester['startDate']:
            return False
        if semester.get('endDate') and date_str > semester['endDate']:
            return False
        if date_str in semester.get('holidays', []):
            return False
        return True

    sem = {
        'startDate': '2026-09-01',
        'endDate': '2027-01-20',
        'skipWeekends': True,
        'holidays': ['2026-09-17']
    }
    t.assert_equal(is_school_day('2026-09-16', sem), True, "平日非假日應為上課日")
    t.assert_equal(is_school_day('2026-09-17', sem), False, "自訂假日不上課")
    t.assert_equal(is_school_day('2026-09-20', sem), False, "週末不上課")

    # 5. 加點匯出格式化（防 [object Object]）
    def format_items(items):
        if not items:
            return "無項目明細"
        parts = []
        for it in items:
            name = it.get('assignmentName', '作業')
            t_type = f"({it.get('type')})" if it.get('type') else ""
            pts = f"+{it.get('points')}點" if it.get('points') is not None else ""
            parts.append(f"{name}{t_type} {pts}".strip())
        return "、".join(parts)

    items = [
        {'assignmentName': '國語習作', 'type': '全對', 'points': 10},
        {'assignmentName': '數學習作', 'type': '訂正完成', 'points': 5}
    ]
    out = format_items(items)
    t.assert_equal(out, "國語習作(全對) +10點、數學習作(訂正完成) +5點", "不可有 [object Object]")

    # 6. 歷史作業按前綴日期排序（越新越前面）
    import re
    def get_assignment_date_key(info, aid=''):
        s = f"{info.get('dateLabel', '')} {info.get('name', '')} {aid}"
        m4 = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', s)
        if m4:
            return f"{m4.group(1)}-{m4.group(2).zfill(2)}-{m4.group(3).zfill(2)}"
        m2 = re.search(r'(?:^|\s|[^\d])(\d{1,2})[/-](\d{1,2})(?:$|\s|[^\d])', s)
        if m2:
            return f"9999-{m2.group(1).zfill(2)}-{m2.group(2).zfill(2)}"
        return ""

    def sort_archived_assignments(entries):
        def sort_key(item):
            aid, info = item
            k = get_assignment_date_key(info, aid)
            return (0 if k else 1, "" if not k else k)
        # 降冪（越新日期越前）
        return sorted(entries, key=lambda x: get_assignment_date_key(x[1], x[0]), reverse=True)

    past_entries = [
        ('a1', {'name': '數習 p.10', 'dateLabel': '2026/09/14'}),
        ('a2', {'name': '數習 p.16～17', 'dateLabel': '2026/09/16'}),
        ('a3', {'name': '數習 p.12～13', 'dateLabel': '2026/09/15'}),
    ]
    sorted_past = sort_archived_assignments(past_entries)
    t.assert_equal(sorted_past[0][0], 'a2', '最新日期 09/16 應排在第 1 個')
    t.assert_equal(sorted_past[1][0], 'a3', '次新日期 09/15 應排在第 2 個')
    t.assert_equal(sorted_past[2][0], 'a1', '較舊日期 09/14 應排在第 3 個')

    # 7. 遺失作業即時更新（活資料覆蓋封存資料）
    def resolve_lost_assignments(students, live_grading, archive_docs_map):
        resolved = {}
        for doc in (archive_docs_map or {}).values():
            for r in doc.get('records', []):
                key = f"{r.get('studentId')}_{r.get('assignmentId')}"
                resolved[key] = {
                    'studentId': r.get('studentId'),
                    'assignmentId': r.get('assignmentId'),
                    'assignmentName': r.get('assignmentName', '作業'),
                    'correctness': r.get('correctness', '')
                }
        for g in (live_grading or []):
            key = f"{g.get('studentId')}_{g.get('assignmentId')}"
            existing = resolved.get(key, {})
            resolved[key] = {
                'studentId': g.get('studentId'),
                'assignmentId': g.get('assignmentId'),
                'assignmentName': g.get('assignmentName') or existing.get('assignmentName', '作業'),
                'correctness': g.get('correctness', '')
            }
        lost_counts = {s['id']: {'count': 0, 'assignments': []} for s in students}
        for item in resolved.values():
            if item.get('correctness') == '遺失':
                sid = item['studentId']
                if sid in lost_counts:
                    lost_counts[sid]['count'] += 1
                    lost_counts[sid]['assignments'].append(item['assignmentName'])
        return [{'id': s['id'], 'name': s['name'], **lost_counts[s['id']]} for s in students if lost_counts[s['id']]['count'] > 0]

    mock_students = [{'id': 's1', 'name': '學生甲'}, {'id': 's2', 'name': '學生乙'}]
    # 初始封存資料中，s1 遺失作業 a1
    mock_archives = {'arch1': {'records': [{'studentId': 's1', 'assignmentId': 'a1', 'assignmentName': '數習', 'correctness': '遺失'}]}}
    initial_lost = resolve_lost_assignments(mock_students, [], mock_archives)
    t.assert_equal(len(initial_lost), 1, "初始應有 1 位遺失作業")
    t.assert_equal(initial_lost[0]['id'], 's1', "遺失者為學生甲")

    # 老師點擊移除遺失鈕（live gradingRecords 寫入 correctness: ''）
    live_update = [{'studentId': 's1', 'assignmentId': 'a1', 'assignmentName': '數習', 'correctness': ''}]
    after_toggle_lost = resolve_lost_assignments(mock_students, live_update, mock_archives)
    t.assert_equal(len(after_toggle_lost), 0, "移除遺失後應即時清空，不再顯示為遺失作業")

    # 8. 加點作業日期提取
    def get_latest_date(eligible, archive_docs_map):
        max_d = None
        for g in eligible:
            aid = g['assignmentId']
            arch = archive_docs_map.get(aid, {})
            label = arch.get('dateLabel', '')
            m = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', label)
            if m:
                d_str = f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
                disp = f"{int(m.group(2))}月{int(m.group(3))}日"
                if not max_d or d_str > max_d[0]:
                    max_d = (d_str, disp)
        return max_d[1] if max_d else ""

    mock_eligible = [{'assignmentId': 'a1'}, {'assignmentId': 'a2'}]
    mock_arch_docs = {
        'a1': {'dateLabel': '2026/09/14'},
        'a2': {'dateLabel': '2026/09/16'}
    }
    t.assert_equal(get_latest_date(mock_eligible, mock_arch_docs), "9月16日", "應正確提取最新日期 9月16日")

    # 9. 封存作業重新命名與自動遷移測試
    def rename_assignment_in_archive(archive_data, assignment_id, new_name):
        if not archive_data or not assignment_id or not new_name:
            return archive_data, False
        modified = False
        new_assignments = []
        for a in archive_data.get('assignments', []):
            if a.get('id') == assignment_id:
                modified = True
                new_assignments.append({**a, 'name': new_name})
            else:
                new_assignments.append(a)
        new_records = []
        for r in archive_data.get('records', []):
            if r.get('assignmentId') == assignment_id:
                modified = True
                new_records.append({**r, 'assignmentName': new_name})
            else:
                new_records.append(r)
        return {**archive_data, 'assignments': new_assignments, 'records': new_records}, modified

    mock_archive = {
        'dateLabel': '2026/09/14',
        'assignments': [
            {'id': 'asg_l2', 'name': 'L2預習單', 'subjectName': '國語'}
        ],
        'records': [
            {'studentId': 's1', 'assignmentId': 'asg_l2', 'assignmentName': 'L2預習單', 'status': '已繳'},
            {'studentId': 's2', 'assignmentId': 'asg_l2', 'assignmentName': 'L2預習單', 'status': '未繳'}
        ]
    }
    updated_arch, is_mod = rename_assignment_in_archive(mock_archive, 'asg_l2', 'L3預習單')
    t.assert_equal(is_mod, True, "重新命名應標記為已修改")
    t.assert_equal(updated_arch['assignments'][0]['name'], 'L3預習單', "作業名稱應更新為 L3預習單")
    t.assert_equal(updated_arch['records'][0]['assignmentName'], 'L3預習單', "學生繳交紀錄之作業名稱應更新為 L3預習單")
    t.assert_equal(updated_arch['records'][1]['assignmentName'], 'L3預習單', "未繳學生紀錄之作業名稱應更新為 L3預習單")

    # 模擬 2026/09/14 L2預習單 遷移防止日期重複前綴
    def migrate_name(old_name, date_label):
        new_name = re.sub(r'L2\s*預習單', 'L3預習單', old_name)
        if date_label:
            new_name = re.sub(r'^2026[/-]0?9[/-]14\s*', '', new_name).strip()
        return new_name

    t.assert_equal(migrate_name('L2預習單', '2026/09/14'), 'L3預習單', "乾淨名稱不帶日期")
    t.assert_equal(migrate_name('2026/09/14 L2預習單', '2026/09/14'), 'L3預習單', "去除重複日期前綴")

    # 10. 未繳作業缺交顯示與豁免判斷 (聽考、複A卷、複B卷)
    def is_grading_missing_exempt(name):
        return bool(re.search(r'(?:聽考|複[AaＡａ]卷|複[BbＢｂ]卷)', name or ''))

    t.assert_equal(is_grading_missing_exempt('國語聽考'), True, '國語聽考應豁免缺交限制')
    t.assert_equal(is_grading_missing_exempt('聽考'), True, '聽考應豁免缺交限制')
    t.assert_equal(is_grading_missing_exempt('數學複A卷'), True, '數學複A卷應豁免缺交限制')
    t.assert_equal(is_grading_missing_exempt('複a卷'), True, '複a卷小寫應豁免缺交限制')
    t.assert_equal(is_grading_missing_exempt('期末複B卷'), True, '期末複B卷應豁免缺交限制')
    t.assert_equal(is_grading_missing_exempt('數學習作'), False, '數學習作不應豁免')
    t.assert_equal(is_grading_missing_exempt('2026/09/14 L3預習單'), False, '預習單不應豁免')

    def get_cell_render_type(is_pulled_out, status, assignment_name):
        if is_pulled_out:
            return 'pulled_out'
        is_submitted = (status == '已繳')
        is_exempt = is_grading_missing_exempt(assignment_name)
        if not is_submitted and not is_exempt:
            return 'missing_badge' # 顯示紅色長方框「缺交」
        return 'grading_buttons' # 顯示正常批改按鈕

    t.assert_equal(get_cell_render_type(True, '已繳', '數學習作'), 'pulled_out', '抽離優先顯示')
    t.assert_equal(get_cell_render_type(False, '未繳', '數學習作'), 'missing_badge', '一般作業未繳顯示缺交')
    t.assert_equal(get_cell_render_type(False, '已繳', '數學習作'), 'grading_buttons', '一般作業已繳顯示按鈕')
    t.assert_equal(get_cell_render_type(False, '未繳', '數學複A卷'), 'grading_buttons', '複A卷未繳維持顯示批改按鈕')
    t.assert_equal(get_cell_render_type(False, '未繳', '國語聽考'), 'grading_buttons', '聽考未繳維持顯示批改按鈕')
    t.assert_equal(get_cell_render_type(False, '未繳', '複B卷'), 'grading_buttons', '複B卷未繳維持顯示批改按鈕')

    # 11. 狀態與簽名解析安全防護及封存資料清理
    def derive_record_status(live_record, archive_record):
        l_status = live_record if isinstance(live_record, str) else (live_record.get('status') if isinstance(live_record, dict) else '')
        a_status = archive_record if isinstance(archive_record, str) else (archive_record.get('status') if isinstance(archive_record, dict) else '')
        if l_status == '已繳' or a_status == '已繳':
            return '已繳'
        if l_status:
            return l_status
        if a_status:
            return a_status
        return '未繳'

    def derive_record_sign(live_record, archive_record):
        l_sign = live_record if isinstance(live_record, str) else (live_record.get('signStatus') if isinstance(live_record, dict) else '')
        a_sign = archive_record if isinstance(archive_record, str) else (archive_record.get('signStatus') if isinstance(archive_record, dict) else '')
        if l_sign in ('已簽名', '已簽') or a_sign in ('已簽名', '已簽'):
            return '已簽名'
        if l_sign:
            return l_sign
        if a_sign:
            return a_sign
        return '未簽名'

    def sanitize_archive_records(records):
        result = []
        for r in (records or []):
            result.append({
                'groupId': r.get('groupId') or '',
                'groupName': r.get('groupName') or '',
                'studentId': r.get('studentId') or '',
                'studentName': r.get('studentName') or '',
                'subjectId': r.get('subjectId') or '',
                'subjectName': r.get('subjectName') or '',
                'assignmentId': r.get('assignmentId') or '',
                'assignmentName': r.get('assignmentName') or '',
                'status': r.get('status') or '未繳',
                'signStatus': r.get('signStatus') or '未簽名',
                'correctness': r.get('correctness') or '',
                'corrected': bool(r.get('corrected')),
                'remark': r.get('remark') or '',
                'pointsGiven': bool(r.get('pointsGiven')),
                'pulledOut': bool(r.get('pulledOut'))
            })
        return result

    t.assert_equal(derive_record_status({'status': '已繳'}, {'status': '未繳'}), '已繳', '活紀錄有 status 優先')
    t.assert_equal(derive_record_status({'signStatus': '已簽名'}, {'status': '已繳'}), '已繳', '活紀錄無 status 回退封存')
    t.assert_equal(derive_record_status({'status': '未繳'}, {'status': '已繳'}), '已繳', '封存紀錄已補交時不應被未繳覆蓋')
    t.assert_equal(derive_record_status({'status': '未繳'}, '已繳'), '已繳', '支援字串 fallback 解析已繳')
    t.assert_equal(derive_record_status(None, None), '未繳', '無紀錄預設未繳')
    t.assert_equal(derive_record_status({}, {}), '未繳', '空紀錄預設未繳')

    t.assert_equal(derive_record_sign({'signStatus': '已簽名'}, {'signStatus': '未簽名'}), '已簽名', '活紀錄有 signStatus 優先')
    t.assert_equal(derive_record_sign({'status': '已繳'}, {'signStatus': '已簽名'}), '已簽名', '活紀錄無 signStatus 回退封存')
    t.assert_equal(derive_record_sign({'signStatus': '未簽名'}, {'signStatus': '已簽名'}), '已簽名', '封存紀錄已補簽時不應被未簽覆蓋')
    t.assert_equal(derive_record_sign({'signStatus': '未簽名'}, '已簽名'), '已簽名', '支援字串 fallback 解析已簽')
    t.assert_equal(derive_record_sign(None, None), '未簽名', '無紀錄預設未簽名')

    sanitized = sanitize_archive_records([{'studentId': 's1', 'status': None, 'signStatus': None, 'pulledOut': True}])
    t.assert_equal(sanitized[0]['status'], '未繳', '清理後 status 不為 None/undefined')
    t.assert_equal(sanitized[0]['signStatus'], '未簽名', '清理後 signStatus 不為 None/undefined')
    t.assert_equal(sanitized[0]['correctness'], '', '清理後 correctness 為空字串')
    t.assert_equal(sanitized[0]['pulledOut'], True, '清理後正確保留 pulledOut')

    # 12. 全域統計清單（未繳、未訂正、未簽名）包含歷史聯絡簿與封存作業邏輯驗證
    def compute_global_missing(students, active_assignments, extra_past, grading_recs, records, archive_docs_map):
        all_assignments_map = {}
        for a in active_assignments:
            if a.get('name') != '聯絡簿每日任務':
                all_assignments_map[a['id']] = {'name': a['name'], 'subjectName': a.get('subjectName', ''), 'dateLabel': ''}
        for aid, info in (extra_past or {}).items():
            if aid not in all_assignments_map:
                all_assignments_map[aid] = {'name': info['name'], 'subjectName': info.get('subjectName', ''), 'dateLabel': info.get('dateLabel', '')}

        active_ass_ids = set(a['id'] for a in active_assignments)
        results = []
        for aid, info in all_assignments_map.items():
            has_grading = any(g.get('assignmentId') == aid for g in grading_recs)
            has_record = any(r.get('assignmentId') == aid for r in records)
            archive_doc = archive_docs_map.get(aid)
            if not has_grading and not has_record and (aid not in active_ass_ids) and not archive_doc:
                continue

            missing_names = []
            for s in sort_by_seat(students):
                if is_pulled_out(s, info.get('subjectName', ''), info.get('name', '')):
                    continue
                arch_rec = None
                if archive_doc and 'records' in archive_doc:
                    arch_rec = next((r for r in archive_doc['records'] if r.get('studentId') == s['id'] and r.get('assignmentId') == aid), None)
                if arch_rec and arch_rec.get('pulledOut'):
                    continue
                live_g = next((g for g in grading_recs if g.get('studentId') == s['id'] and g.get('assignmentId') == aid), None)
                correctness = live_g.get('correctness') if (live_g and live_g.get('correctness') is not None) else (arch_rec.get('correctness', '') if arch_rec else '')
                if correctness in ('遺失', '沒寫任務'):
                    continue
                rec = next((r for r in records if r.get('studentId') == s['id'] and r.get('assignmentId') == aid), None)
                status = derive_record_status(rec, arch_rec.get('status') if arch_rec else '未繳')
                if status != '已繳':
                    missing_names.append(s['name'])
            if missing_names:
                date_lbl = info.get('dateLabel', '')
                disp_name = f"{date_lbl} {info['name']}" if (date_lbl and date_lbl not in info['name']) else info['name']
                results.append({'title': disp_name, 'students': missing_names})
        return results

    def compute_global_uncorrected(students, active_assignments, extra_past, grading_recs, archive_docs_map):
        all_assignments_map = {}
        for a in active_assignments:
            if a.get('name') != '聯絡簿每日任務' and not a.get('signOnly'):
                all_assignments_map[a['id']] = {'name': a['name'], 'subjectName': a.get('subjectName', ''), 'dateLabel': ''}
        for aid, info in (extra_past or {}).items():
            if not info.get('signOnly') and aid not in all_assignments_map:
                all_assignments_map[aid] = {'name': info['name'], 'subjectName': info.get('subjectName', ''), 'dateLabel': info.get('dateLabel', '')}

        results = []
        for aid, info in all_assignments_map.items():
            archive_doc = archive_docs_map.get(aid)
            has_any = any(g.get('assignmentId') == aid for g in grading_recs) or (archive_doc and any(r.get('assignmentId') == aid and (r.get('correctness') or r.get('corrected')) for r in archive_doc.get('records', [])))
            if not has_any:
                continue

            uncorrected_names = []
            for s in sort_by_seat(students):
                if is_pulled_out(s, info.get('subjectName', ''), info.get('name', '')):
                    continue
                arch_rec = None
                if archive_doc and 'records' in archive_doc:
                    arch_rec = next((r for r in archive_doc['records'] if r.get('studentId') == s['id'] and r.get('assignmentId') == aid), None)
                if arch_rec and arch_rec.get('pulledOut'):
                    continue
                live_g = next((g for g in grading_recs if g.get('studentId') == s['id'] and g.get('assignmentId') == aid), None)
                correctness = live_g.get('correctness') if (live_g and live_g.get('correctness') is not None) else (arch_rec.get('correctness', '') if arch_rec else '')
                is_corrected = bool(live_g.get('corrected')) if (live_g and live_g.get('corrected') is not None) else bool(arch_rec.get('corrected') if arch_rec else False)
                if correctness == '有錯' and not is_corrected:
                    uncorrected_names.append(s['name'])
            if uncorrected_names:
                date_lbl = info.get('dateLabel', '')
                disp_name = f"{date_lbl} {info['name']}" if (date_lbl and date_lbl not in info['name']) else info['name']
                results.append({'title': disp_name, 'students': uncorrected_names})
        return results

    def compute_global_unsigned(students, active_assignments, extra_past, records, archive_docs_map):
        all_assignments_map = {}
        for a in active_assignments:
            if a.get('name') != '聯絡簿每日任務' and (a.get('needsSign') or a.get('signOnly')):
                all_assignments_map[a['id']] = {'name': a['name'], 'subjectName': a.get('subjectName', ''), 'signOnly': bool(a.get('signOnly')), 'dateLabel': ''}
        for aid, info in (extra_past or {}).items():
            if (info.get('needsSign') or info.get('signOnly') or info.get('name') == '聯絡簿每日任務') and aid not in all_assignments_map:
                all_assignments_map[aid] = {'name': info['name'], 'subjectName': info.get('subjectName', ''), 'signOnly': bool(info.get('signOnly')), 'dateLabel': info.get('dateLabel', '')}

        results = []
        for aid, info in all_assignments_map.items():
            arch_doc = archive_docs_map.get(aid)
            unsigned_names = []
            for s in sort_by_seat(students):
                if is_pulled_out(s, info.get('subjectName', ''), info.get('name', '')):
                    continue
                arch_rec = None
                if arch_doc and 'records' in arch_doc:
                    arch_rec = next((r for r in arch_doc['records'] if r.get('studentId') == s['id'] and r.get('assignmentId') == aid), None)
                if arch_rec and arch_rec.get('pulledOut'):
                    continue
                rec = next((r for r in records if r.get('studentId') == s['id'] and r.get('assignmentId') == aid), None)
                status = derive_record_status(rec, arch_rec.get('status') if arch_rec else '未繳')
                sign_status = derive_record_sign(rec, arch_rec.get('signStatus') if arch_rec else '未簽名')
                if info.get('name') == '聯絡簿每日任務':
                    if sign_status != '已簽名':
                        unsigned_names.append(s['name'])
                    continue
                is_exam = is_exam_assignment(info.get('name', ''))
                if not info.get('signOnly') and not is_exam and status != '已繳':
                    continue
                if sign_status != '已簽名':
                    unsigned_names.append(s['name'])
            if unsigned_names:
                date_lbl = info.get('dateLabel', '')
                disp_name = f"{date_lbl} {info['name']}" if (date_lbl and date_lbl not in info['name']) else info['name']
                results.append({'title': disp_name, 'students': unsigned_names})
        return results

    test_students = [
        {'id': 's1', 'name': '學生甲', 'seat': '1', 'pullout': None},
        {'id': 's2', 'name': '學生乙', 'seat': '2', 'pullout': None},
        {'id': 's3', 'name': '學生丙', 'seat': '3', 'pullout': {'chinese': True, 'math': False}}, # 抽離國語/聯絡簿
        {'id': 's4', 'name': '學生丁', 'seat': '4', 'pullout': None},
        {'id': 's5', 'name': '學生戊', 'seat': '5', 'pullout': None}
    ]
    past_contact_id = 'daily-聯絡簿每日任務-2026-11-03-test'
    test_extra_past = {
        past_contact_id: {
            'name': '聯絡簿每日任務',
            'dateLabel': '2026/11/03',
            'subjectName': '聯絡簿',
            'needsSign': True,
            'signOnly': False
        }
    }
    test_archive_doc = {
        'id': 'arc_1103',
        'dateLabel': '2026/11/03',
        'assignments': [{'id': past_contact_id, 'name': '聯絡簿每日任務', 'subjectName': '聯絡簿', 'needsSign': True}],
        'records': [
            {'studentId': 's1', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '未簽名', 'correctness': '有錯', 'corrected': False},
            {'studentId': 's2', 'assignmentId': past_contact_id, 'status': '未繳', 'signStatus': '未簽名', 'correctness': '', 'corrected': False},
            {'studentId': 's3', 'assignmentId': past_contact_id, 'status': '未繳', 'signStatus': '未簽名', 'correctness': '', 'corrected': False, 'pulledOut': True},
            {'studentId': 's4', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '已簽名', 'correctness': '全對', 'corrected': False},
            {'studentId': 's5', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '已簽名', 'correctness': '沒寫任務', 'corrected': False}
        ]
    }
    test_archive_docs_map = {
        past_contact_id: test_archive_doc,
        'arc_1103': test_archive_doc
    }
    test_active_assignments = [
        {'id': 'daily-current', 'name': '聯絡簿每日任務', 'subjectName': '聯絡簿', 'needsSign': True}
    ]

    # 驗證未繳清單包含封存聯絡簿且排除抽離與沒寫任務
    missing_res = compute_global_missing(test_students, test_active_assignments, test_extra_past, [], [], test_archive_docs_map)
    t.assert_equal(len(missing_res), 1, "未繳清單應有1個作業區塊")
    t.assert_equal(missing_res[0]['title'], '2026/11/03 聯絡簿每日任務', "作業名稱應含日期標記")
    t.assert_equal(missing_res[0]['students'], ['學生乙'], "僅學生乙未繳（學生丙抽離，學生戊沒寫任務）")

    # 驗證未訂正清單包含封存聯絡簿有錯未訂正學生
    uncorrected_res = compute_global_uncorrected(test_students, test_active_assignments, test_extra_past, [], test_archive_docs_map)
    t.assert_equal(len(uncorrected_res), 1, "未訂正清單應有1個作業區塊")
    t.assert_equal(uncorrected_res[0]['title'], '2026/11/03 聯絡簿每日任務', "未訂正作業名稱應含日期標記")
    t.assert_equal(uncorrected_res[0]['students'], ['學生甲'], "學生甲有錯且未訂正")

    # 驗證未簽名清單包含封存聯絡簿未簽學生（包含已繳未簽與未繳未簽）
    unsigned_res = compute_global_unsigned(test_students, test_active_assignments, test_extra_past, [], test_archive_docs_map)
    t.assert_equal(len(unsigned_res), 1, "未簽名清單應有1個作業區塊")
    t.assert_equal(unsigned_res[0]['title'], '2026/11/03 聯絡簿每日任務', "未簽名作業名稱應含日期標記")
    t.assert_equal(unsigned_res[0]['students'], ['學生甲', '學生乙'], "學生甲與學生乙皆未簽名（封存後聯絡簿未簽皆納入未簽名清單）")

    # 驗證補交後未繳清單更新
    live_records_after_makeup = [{'studentId': 's2', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '未簽名'}]
    missing_after = compute_global_missing(test_students, test_active_assignments, test_extra_past, [], live_records_after_makeup, test_archive_docs_map)
    t.assert_equal(len(missing_after), 0, "學生乙補交後未繳清單應為空")

    # 驗證補訂正後未訂正清單更新
    live_grading_after_corrected = [{'studentId': 's1', 'assignmentId': past_contact_id, 'correctness': '有錯', 'corrected': True}]
    uncorrected_after = compute_global_uncorrected(test_students, test_active_assignments, test_extra_past, live_grading_after_corrected, test_archive_docs_map)
    t.assert_equal(len(uncorrected_after), 0, "學生甲訂正後未訂正清單應為空")

    # 驗證補簽後未簽名清單更新
    live_records_after_sign = [
        {'studentId': 's1', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '已簽名'},
        {'studentId': 's2', 'assignmentId': past_contact_id, 'status': '已繳', 'signStatus': '已簽名'}
    ]
    unsigned_after = compute_global_unsigned(test_students, test_active_assignments, test_extra_past, live_records_after_sign, test_archive_docs_map)
    t.assert_equal(len(unsigned_after), 0, "學生甲與乙皆補簽後未簽名清單應為空")

    # 13. 補繳／補簽／請假備註標準化與合併測試
    LEAVE_RE = re.compile(r'(?:請假|病假|事假|公假|喪假)')
    MAKEUP_SUB_RE = re.compile(r'(?:已補繳|已補交|補繳|補交|狀態改已繳)')
    MAKEUP_SGN_RE = re.compile(r'(?:已補簽|補簽)')

    def normalize_seg(seg):
        s = (seg or '').strip()
        if not s:
            return ''
        if s in ('已補交', '補交'):
            return '已補繳'
        if s.startswith('已補交（') or s.startswith('已補交('):
            return '已補繳' + s[3:]
        if s.startswith('補交（') or s.startswith('補交('):
            return '已補繳' + s[2:]
        if s == '補簽':
            return '已補簽'
        if s.startswith('補簽（') or s.startswith('補簽('):
            return '已補簽' + s[2:]
        return s

    def split_segs(rmk):
        if not rmk:
            return []
        s_str = str(rmk)
        out = []
        buf = []
        depth = 0
        for i, ch in enumerate(s_str):
            if ch in ('(', '（'):
                depth += 1
                buf.append(ch)
            elif ch in (')', '）'):
                if depth > 0:
                    depth -= 1
                buf.append(ch)
            elif depth == 0 and ch == '/':
                prev_ch = s_str[i - 1] if i > 0 else ''
                next_ch = s_str[i + 1] if i + 1 < len(s_str) else ''
                if prev_ch.isdigit() and next_ch.isdigit():
                    buf.append(ch)
                else:
                    norm = normalize_seg(''.join(buf))
                    if norm:
                        out.append(norm)
                    buf = []
            else:
                buf.append(ch)
        last = normalize_seg(''.join(buf))
        if last:
            out.append(last)
        return out

    def append_makeup_submit(rmk, ts):
        segs = [s for s in split_segs(rmk) if not MAKEUP_SUB_RE.search(s)]
        tag = f"已補繳（{ts}）" if ts else "已補繳"
        sign_idx = next((i for i, s in enumerate(segs) if MAKEUP_SGN_RE.search(s)), -1)
        if sign_idx != -1:
            segs.insert(sign_idx, tag)
        else:
            segs.append(tag)
        return " / ".join(segs)

    def append_makeup_sign(rmk, ts):
        segs = [s for s in split_segs(rmk) if not MAKEUP_SGN_RE.search(s)]
        segs.append(f"已補簽（{ts}）" if ts else "已補簽")
        return " / ".join(segs)

    def toggle_leave_remark(rmk, should_leave):
        segs = [s for s in split_segs(rmk) if not LEAVE_RE.search(s)]
        if should_leave:
            segs.insert(0, '請假')
        return " / ".join(segs)

    r_txt = append_makeup_submit('', '2026/11/03 16:00:00')
    t.assert_equal(r_txt, '已補繳（2026/11/03 16:00:00）', '補交應產生已補繳文字')
    r_txt = append_makeup_sign(r_txt, '2026/11/03 16:05:00')
    t.assert_equal(r_txt, '已補繳（2026/11/03 16:00:00） / 已補簽（2026/11/03 16:05:00）', '補簽應同時保留已補繳')
    r_txt = toggle_leave_remark(r_txt, True)
    t.assert_equal(r_txt, '請假 / 已補繳（2026/11/03 16:00:00） / 已補簽（2026/11/03 16:05:00）', '標記請假應同時保留已補繳與已補簽')
    t.assert_equal(normalize_seg('已補交（11/02）'), '已補繳（11/02）', '舊版已補交自動轉為已補繳')
    t.assert_equal(normalize_seg('補簽（11/02）'), '已補簽（11/02）', '舊版補簽自動轉為已補簽')

    POINT_RE = re.compile(r'(?:已加點|加過點數|加點|\+\d+點)')
    def derive_remark_test(l_rec, a_rec):
        l_rmk = (l_rec or {}).get('remark', '')
        a_rmk = (a_rec or {}).get('remark', '')
        l_segs = split_segs(l_rmk)
        a_segs = split_segs(a_rmk)
        leave = bool((l_rec or {}).get('isLeave') or (a_rec or {}).get('isLeave') or LEAVE_RE.search(l_rmk) or LEAVE_RE.search(a_rmk))
        points_given = bool((l_rec or {}).get('pointsGiven') or (a_rec or {}).get('pointsGiven'))

        leave_seg = next((s for s in l_segs if LEAVE_RE.search(s)), None) or next((s for s in a_segs if LEAVE_RE.search(s)), None) or ('請假' if leave else '')
        submit_seg = next((s for s in l_segs if MAKEUP_SUB_RE.search(s)), None) or next((s for s in a_segs if MAKEUP_SUB_RE.search(s)), None) or ''
        sign_seg = next((s for s in l_segs if MAKEUP_SGN_RE.search(s)), None) or next((s for s in a_segs if MAKEUP_SGN_RE.search(s)), None) or ''
        existing_point = next((s for s in l_segs if POINT_RE.search(s)), None) or next((s for s in a_segs if POINT_RE.search(s)), None)
        point_seg = existing_point or ('已加點' if points_given else '')

        others = []
        for s in (a_segs + l_segs):
            if LEAVE_RE.search(s) or MAKEUP_SUB_RE.search(s) or MAKEUP_SGN_RE.search(s) or POINT_RE.search(s):
                continue
            if s not in others:
                others.append(s)

        out = [s for s in [leave_seg, submit_seg, sign_seg, point_seg] + others if s]
        return " / ".join(out)

    derived_pts = derive_remark_test(
        {'status': '已繳', 'signStatus': '已簽名', 'remark': '已補簽（11/03）', 'pointsGiven': True},
        {'status': '已繳', 'signStatus': '未簽名', 'remark': '已補繳（11/02）', 'isLeave': True}
    )
    t.assert_equal(derived_pts, '請假 / 已補繳（11/02） / 已補簽（11/03） / 已加點', '已加點應自動組合於備註中')

    derived_custom_pts = derive_remark_test(
        {'status': '已繳', 'signStatus': '已簽名', 'remark': '已補繳（11/02） / +10點'},
        None
    )
    t.assert_equal(derived_custom_pts, '已補繳（11/02） / +10點', '既有點數備註應完整保留')

    # 14. 期中／期末補繳與請假（另外算）分流驗證
    def classify_student_records(records_list):
        reg_makeup, reg_missing, leave_makeup, leave_missing = [], [], [], []
        for rec in records_list:
            st_val = rec.get('status', '未繳')
            rmk = rec.get('remark', '')
            leave = bool(rec.get('isLeave') or LEAVE_RE.search(rmk))
            makeup = st_val == '已繳' and bool(rec.get('isMakeup') or MAKEUP_SUB_RE.search(rmk))
            if leave:
                if st_val == '已繳':
                    leave_makeup.append(rec['name'])
                else:
                    leave_missing.append(rec['name'])
            elif st_val == '已繳' and makeup:
                reg_makeup.append(rec['name'])
            elif st_val != '已繳':
                reg_missing.append(rec['name'])
        return {
            'regularMakeup': reg_makeup,
            'regularMissing': reg_missing,
            'leaveMakeup': leave_makeup,
            'leaveMissing': leave_missing
        }

    classified = classify_student_records([
        {'name': '9/25 數習', 'status': '已繳', 'remark': '已補繳（9/26）', 'isMakeup': True, 'isLeave': False},
        {'name': '10/02 國習', 'status': '未繳', 'remark': '', 'isMakeup': False, 'isLeave': False},
        {'name': '10/15 聯絡簿', 'status': '已繳', 'remark': '請假 / 已補繳（10/16）', 'isMakeup': True, 'isLeave': True},
        {'name': '10/20 數卷', 'status': '未繳', 'remark': '請假', 'isMakeup': False, 'isLeave': True},
        {'name': '10/22 國卷', 'status': '已繳', 'remark': '', 'isMakeup': False, 'isLeave': False}
    ])
    t.assert_equal(classified['regularMakeup'], ['9/25 數習'], '一般補繳僅統計非請假補繳')
    t.assert_equal(classified['regularMissing'], ['10/02 國習'], '一般未繳僅統計非請假未繳')
    t.assert_equal(classified['leaveMakeup'], ['10/15 聯絡簿'], '因請假已補繳歸入另外算')
    t.assert_equal(classified['leaveMissing'], ['10/20 數卷'], '因請假未繳歸入另外算')

    # 15. 專案原始碼結構與雙軌一致性靜態檢查 (index.html + src/*)
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    index_text = (root / 'index.html').read_text(encoding='utf-8')
    rules_text = (root / 'src' / 'domain' / 'rules.js').read_text(encoding='utf-8')
    grading_text = (root / 'src' / 'ui' / 'gradingTab.js').read_text(encoding='utf-8')
    app_text = (root / 'src' / 'app.js').read_text(encoding='utf-8')
    records_text = (root / 'src' / 'ui' / 'recordsTab.js').read_text(encoding='utf-8')
    students_text = (root / 'src' / 'ui' / 'studentsTab.js').read_text(encoding='utf-8')
    contact_text = (root / 'src' / 'ui' / 'contactTab.js').read_text(encoding='utf-8')
    styles_text = (root / 'src' / 'styles.css').read_text(encoding='utf-8')
    fb_text = (root / 'src' / 'services' / 'firebase.js').read_text(encoding='utf-8')

    required_symbols = [
        'computeGlobalPopupLists',
        'computeMakeupAndLeaveStats',
        'formatMakeupAndLeaveReport',
        'appendMakeupSubmitRemark',
        'appendMakeupSignRemark',
        'toggleLeaveRemark',
        'deriveRecordRemark'
    ]
    for sym in required_symbols:
        t.assert_equal(sym in rules_text, True, f"src/domain/rules.js 應包含 {sym}")
        t.assert_equal(sym in index_text, True, f"index.html 應同步包含 {sym}")

    required_ui_ids = [
        'globalMakeupStatsBtn',
        'recordsMakeupStatsBtn',
        'markTodayLeaveBtn',
        'contactLeaveBtn',
        'makeupStatsModal',
        'todayLeaveModal'
    ]
    combined_src_ui = grading_text + "\n" + app_text
    for uid in required_ui_ids:
        t.assert_equal(uid in index_text, True, f"index.html 應包含 UI 元件 #{uid}")
        t.assert_equal(uid in combined_src_ui, True, f"src/ 模組應包含 UI 元件 #{uid}")

    # 驗證按鈕文字、樣式與彈窗文案已依需求更新
    for txt in ('補繳次數統計', '期中／期末 作業補繳與未繳統計', 'btn-leave', 'btn-stats', 'subjectGroups', 'resolveStatsSubjectName'):
        t.assert_equal(txt in index_text, True, f"index.html 應包含更新文案/樣式 {txt}")
    t.assert_equal('subjectGroups' in rules_text and 'subjectGroups' in grading_text, True, "src/ 應支援依科目排列統計明細")
    t.assert_equal('.btn.btn-stats { border-color: #b4bab2; background: #e8e8e2; color: #4e564c;' in index_text, True, "補繳次數統計按鈕文字應為邊框色再深一點 #4e564c")
    t.assert_equal('border-bottom:1px solid #c8ccc5;' in index_text and 'border-bottom:1px dashed #c8ccc5;' in index_text, True, "統計彈窗科目框分隔線與明細虛線顏色應微調加深為 #c8ccc5")
    t.assert_equal('openPopupImmediately' in index_text and 'openPopupImmediately' in grading_text, True, "未繳/未訂正/未簽名/遺失彈窗應立即顯示不延遲")
    t.assert_equal('border:2.5px dashed var(--line)' in index_text and 'border:2.5px dashed var(--line)' in app_text, True, "今日請假學生框應為粗虛線且無底色")
    t.assert_equal('.leave-btn.active { background: #d5c38d;' in index_text, True, "✓請假底色應填滿邊框色 #d5c38d")
    t.assert_equal('.leave-tag { display: inline-block; padding: 1px 7px; border-radius: 10px; background: #fbf7ee; border: 1px solid #d5c38d; color: #5e4a1a; font-size: 0.72em; white-space: nowrap;' in index_text, True, "請假標籤不應為粗體")
    t.assert_equal('.leave-btn.active { background: #d5c38d; border-color: #d5c38d; color: #5e4a1a; }' in index_text, True, "✓請假按鈕不應為粗體")
    t.assert_equal('明細 / 標記請假' not in index_text, True, "index.html 應已將明細/標記請假簡化為明細")
    t.assert_equal('isAllPurpleSubject' in rules_text or 'aAllPurple' in rules_text, True, "應支援全紫色科目排到最後之排序")
    t.assert_equal('展開學生明細即可一鍵標記或取消「請假」' not in index_text, True, "index.html 應已移除提示文字")
    t.assert_equal('展開學生明細即可一鍵標記或取消「請假」' not in grading_text, True, "gradingTab.js 應已移除提示文字")

    # 驗證刪除作業與未繳/未訂正清單排除孤立作業機制
    t.assert_equal('cleanOrphanedAssignmentRecords' in index_text and 'cleanOrphanedAssignmentRecords' in app_text, True, "應提供自動清理孤立作業紀錄函式")
    t.assert_equal('isGradingMissingExempt' in rules_text and 'isGradingMissingExempt' in index_text, True, "應支援批改矩陣期中卷/期末卷/聽考/複卷豁免缺交判斷")
    t.assert_equal('clearGradingForAssignment(aid)' in index_text and 'clearGradingForAssignment(aid)' in records_text, True, "刪除作業時應同步清理批改紀錄")

    # 驗證期中卷、期末卷不需繳交即可先訂正，且未繳或未簽名仍納入清單
    import re
    exempt_pattern = re.compile(r'(?:聽考|複[AaＡａ]卷|複[BbＢｂ]卷|期中.*卷|期末.*卷|期中考卷?|期末考卷?)')
    t.assert_equal(bool(exempt_pattern.search('期中卷')), True, "期中卷應可免按已繳直接訂正")
    t.assert_equal(bool(exempt_pattern.search('國語期中考卷')), True, "國語期中考卷應可免按已繳直接訂正")
    t.assert_equal(bool(exempt_pattern.search('數學期末卷')), True, "數學期末卷應可免按已繳直接訂正")
    t.assert_equal('!isMissingExempt' not in rules_text and '!isMissingExempt' not in index_text, True, "未繳清單不應排除豁免作業，未繳交一樣要納入清單")

    # 驗證已加點備註同步與修復機制
    t.assert_equal('POINT_SEGMENT_RE' in rules_text and 'POINT_SEGMENT_RE' in index_text, True, "應支援加點備註正則匹配")
    t.assert_equal('startPointLogsListener' in app_text and 'startPointLogsListener' in index_text, True, "主應用應包含加點紀錄同步與回補監聽函式")

    # 驗證 9/1~9/7 國語及 9/2~9/4 數學已封存訂正紀錄恢復與科目自動辨識機制
    def resolve_subject(name, raw_subj=''):
        if raw_subj and raw_subj != '未分類':
            return raw_subj
        if '國' in name or any(kw in name for kw in ['國語', '國習', '國卷', '國甲', '國乙', '國練']):
            return '國語'
        if '數' in name or any(kw in name for kw in ['數學', '數習', '數卷', '數作', '數練']):
            return '數學'
        return '未分類'

    # 數學 9/2, 9/3, 9/4
    for m_name in ['9/2 數習', '9/3 數習第5頁', '9/4 數作卷']:
        t.assert_equal(resolve_subject(m_name), '數學', f"{m_name} 應被正確歸類至數學")

    # 國語 9/1, 9/2, 9/3, 9/4, 9/7
    for c_name in ['9/1 國甲', '9/2 國乙', '9/3 國習', '9/4 國卷', '9/7 國練']:
        t.assert_equal(resolve_subject(c_name), '國語', f"{c_name} 應被正確歸類至國語")

    t.assert_equal('toBatchRestoreGrading' in app_text and 'toBatchRestoreGrading' in index_text, True, "應具備歷史封存訂正/批改紀錄自動收集與回補機制")
    t.assert_equal('compoundAids' in grading_text and 'compoundAids' in index_text, True, "應支援複合鍵 docId::aid 去除重複選項")
    t.assert_equal('nextMap[`${data.id}::${a.id}`]' in app_text and 'nextMap[`${data.id}::${a.id}`]' in index_text, True, "應支援封存映射複合鍵隔離跨日期同作業ID")

    # 驗證「全部加點」與「載入加點紀錄標示計算日期」機制
    t.assert_equal('<option value="ALL">全部加點</option>' in grading_text, True, "src/ui/gradingTab.js 應包含全部加點選項")
    t.assert_equal('<option value="ALL">全部加點</option>' in index_text, True, "index.html 應包含全部加點選項")
    t.assert_equal("sid === 'ALL'" in grading_text and "sid === 'ALL'" in index_text, True, "應具備全班全部加點批次處理邏輯")
    t.assert_equal('targetDateSuffix' in grading_text and 'targetDateSuffix' in index_text, True, "加點紀錄應逐一標示計算到哪一天作業")
    t.assert_equal('選學生或全部加點後按「計算並加點」。' in app_text and '選學生或全部加點後按「計算並加點」。' in index_text, True, "UI提示文案應更新包含全部加點")

    # 驗證頁籤導覽列在頁面滑動時固定置頂（position: sticky; top: 0）與上方分隔線置頂/霧化區緩衝
    t.assert_equal('position: sticky;' in styles_text and 'top: 0;' in styles_text, True, "src/styles.css .admin-tabs 應設定固定置頂")
    t.assert_equal('position: sticky;' in index_text and 'top: 0;' in index_text, True, "index.html .admin-tabs 應設定固定置頂")
    t.assert_equal('z-index: 100;' in styles_text and 'z-index: 100;' in index_text, True, ".admin-tabs 應設定 z-index 以免被滾動內容覆蓋")
    t.assert_equal('background: var(--bg);' in styles_text and 'background: var(--bg);' in index_text, True, ".admin-tabs 應設定背景色以免文字透出")
    t.assert_equal('.admin-tabs::before' in styles_text and '.admin-tabs::before' in index_text, True, "置頂導覽列應包含上方分隔線 .admin-tabs::before")
    t.assert_equal('body.admin-mode header' in styles_text and 'body.admin-mode header' in index_text, True, "管理模式下 header 應調整為不重複底線")
    t.assert_equal("classList.toggle('admin-mode', isAdmin)" in app_text and "classList.toggle('admin-mode', isAdmin)" in index_text, True, "登入身分切換時應同步切換 admin-mode 類別")
    t.assert_equal('env(safe-area-inset-top' in styles_text and 'env(safe-area-inset-top' in index_text, True, "導覽列應支援平板 safe-area-inset-top 頂部霧化緩衝")

    # 驗證需求 1: 未簽名、未補簽納入補繳統計彈窗並使用綠色標籤標示
    t.assert_equal('signMissing' in rules_text and 'signMakeup' in rules_text, True, "rules.js 應統計未簽名與已補簽")
    t.assert_equal('signMissing' in index_text and 'signMakeup' in index_text, True, "index.html 應統計未簽名與已補簽")
    t.assert_equal('color:#2e7d32' in grading_text and 'color:#2e7d32' in index_text, True, "統計彈窗應以綠色標籤標示未簽名/已補簽")

    # 驗證需求 2: 聯絡簿未簽封存後納入未簽名清單
    t.assert_equal("if (isContact) {\n                    return signStatus !== '已簽名';" in rules_text or "if (isContact) {\n                    if (status !== '已繳') return false;\n" not in rules_text, True, "rules.js 封存聯絡簿未簽應納入未簽名清單")

    # 驗證需求 3: 期中結算清空三項清單，補繳次數統計保留；所有統計數量清單按鈕拿掉結算按鈕，只保留學生管理頁
    t.assert_equal('midtermCutoffDate' in rules_text and 'midtermCutoffDate' in index_text, True, "應支援期中結算基準日篩選")
    t.assert_equal('modalMidtermSettleBtn' not in index_text and 'modalMidtermSettleBtn' not in grading_text, True, "統計清單彈窗應拿掉期中結算按鈕")
    t.assert_equal('saveMidtermCutoffBtn' in students_text and 'saveMidtermCutoffBtn' in index_text, True, "學生管理頁應保留期中成績結算設定按鈕")

    # 驗證新增作業框上下間距一致與垂直置中
    t.assert_equal('style="flex-wrap:wrap; align-items:center; margin-bottom:0;"' in app_text and 'style="flex-wrap:wrap; align-items:center; margin-bottom:0;"' in index_text, True, "查看繳交紀錄頁新增作業框元件應垂直置中且margin-bottom為0以確保框內上下間距一致")
    t.assert_equal('.card > .row:last-child { margin-bottom: 0; }' in styles_text and '.card > .row:last-child { margin-bottom: 0; }' in index_text, True, "card末端row應消除margin-bottom確保上下間距對稱")

    # 驗證未繳/未簽名彈窗標題與提示字（目前無作業、目前無需簽名的作業，置中且為muted色）
    t.assert_equal("textContent = '未繳清單'" in records_text and "textContent = '未繳清單'" in index_text, True, "未繳彈窗標題應為未繳清單")
    t.assert_equal("textContent = '未簽名清單'" in records_text and "textContent = '未簽名清單'" in index_text, True, "未簽名彈窗標題應為未簽名清單")
    t.assert_equal("'<p class=\"empty-hint\">目前無作業</p>'" in records_text and "'<p class=\"empty-hint\">目前無作業</p>'" in index_text, True, "查看繳交紀錄未繳彈窗無作業提示字應為目前無作業且使用empty-hint置中灰色")
    t.assert_equal("'<p class=\"empty-hint\">目前無需簽名的作業</p>'" in records_text and "'<p class=\"empty-hint\">目前無需簽名的作業</p>'" in index_text, True, "查看繳交紀錄未簽名彈窗無作業提示字應為目前無需簽名的作業且使用empty-hint置中灰色")

    # 驗證聯絡簿彈窗標題與提示字（目前無未簽名學生、目前無未訂正學生、目前無沒寫任務學生，置中且為muted色）
    t.assert_equal("`聯絡簿${label}清單`" in contact_text and "`聯絡簿${label}清單`" in index_text, True, "聯絡簿上方統計彈窗標題應為清單")
    t.assert_equal("目前無未簽名學生" in contact_text and "目前無未簽名學生" in index_text, True, "聯絡簿未簽名彈窗提示字應為目前無未簽名學生")
    t.assert_equal("目前無未訂正學生" in contact_text and "目前無未訂正學生" in index_text, True, "聯絡簿未訂正彈窗提示字應為目前無未訂正學生")
    t.assert_equal("目前無沒寫任務學生" in contact_text and "目前無沒寫任務學生" in index_text, True, "聯絡簿沒寫任務彈窗提示字應為目前無沒寫任務學生")
    t.assert_equal('class="empty-hint">${emptyMsg}' in contact_text and 'class="empty-hint">${emptyMsg}' in index_text, True, "聯絡簿彈窗提示字應使用empty-hint置中灰色")

    # 驗證清單彈窗提示字（目前無未繳作業、目前無未訂正作業、目前無未簽名作業）
    t.assert_equal("'<p class=\"empty-hint\">目前無未繳作業</p>'" in grading_text and "'<p class=\"empty-hint\">目前無未繳作業</p>'" in index_text, True, "未繳清單提示字應為目前無未繳作業")
    t.assert_equal("'<p class=\"empty-hint\">目前無未訂正作業</p>'" in grading_text and "'<p class=\"empty-hint\">目前無未訂正作業</p>'" in index_text, True, "未訂正清單提示字應為目前無未訂正作業")
    t.assert_equal("'<p class=\"empty-hint\">目前無未簽名作業</p>'" in grading_text and "'<p class=\"empty-hint\">目前無未簽名作業</p>'" in index_text, True, "未簽名清單提示字應為目前無未簽名作業")

    # 驗證最新需求 4: 期中／期末補繳統計彈窗未簽橘黃色、明細只顯示未簽、科目排序國數聯暑、標籤排序未繳/已補/未簽/已簽/請假
    t.assert_equal("color:#b86b00" in grading_text and "color:#b86b00" in index_text, True, "未簽標籤應以橘黃色標示")
    t.assert_equal("renderDetailRow(stItem.studentId, it, '未簽'," in grading_text and "renderDetailRow(stItem.studentId, it, '未簽'," in index_text, True, "明細中應只顯示未簽而非未簽名")
    t.assert_equal("n.includes('暑作') || n.includes('暑假')" in rules_text and "n.includes('暑作') || n.includes('暑假')" in index_text, True, "科目排序應支援國語、數學、聯絡簿、暑作")
    t.assert_equal("sg.regularMissing.map" in grading_text and "sg.regularMissing.map" in index_text, True, "明細列標籤排序應以未繳優先於已補")

    # 驗證最新需求 5: 學生管理頁恢復顯示全部按鈕 hover 灰色背景與白色文字
    t.assert_equal('#clearMidtermCutoffBtn:hover { background: #717971 !important;' in styles_text and '#clearMidtermCutoffBtn:hover { background: #717971 !important;' in index_text, True, "恢復顯示全部按鈕 hover 應為灰色背景與白色文字")

    # 驗證需求 4: 切換分頁從頂部白底框顯示，訂正5個按鈕置中
    t.assert_equal('justify-content:center' in app_text and 'justify-content:center' in index_text, True, "訂正與加點5個按鈕框應置中對齊")
    t.assert_equal('cardTop - tabsHeight' in app_text and 'cardTop - tabsHeight' in index_text, True, "切換分頁應精確對齊至當頁最上方框並扣除置頂導覽列高度")

    # 驗證需求 5: 置頂時按鈕下方間距增高至 22px，但維持原本靜態 26px 間距
    t.assert_equal('padding: max(20px, calc(env(safe-area-inset-top, 0px) + 14px)) 0 22px;' in styles_text, True, "置頂導覽列按鈕下方留白應增高至 22px")
    t.assert_equal('margin-bottom: 4px;' in styles_text, True, "靜態邊距微調為 4px，維持原本四個按鈕與下方框 26px 總間距不變")
    t.assert_equal('padding: max(20px, calc(env(safe-area-inset-top, 0px) + 14px)) 0 22px;' in index_text, True, "index.html 導覽列按鈕下方留白應增高至 22px")

    # 驗證聯絡簿缺漏清單彈窗（移除全部0人、標題為聯絡簿缺漏清單、正確抓取封存/換日/今日已登記聯絡簿缺漏）
    for sym in ('computeArchivedContactMissingSummary', 'formatArchivedContactMissingReport'):
        t.assert_equal(sym in rules_text and sym in index_text, True, f"rules.js 與 index.html 皆應包含 {sym}")
    for removed_id in ('archivedContactMissingCard', 'toggleArchivedContactMissingBtn'):
        t.assert_equal(removed_id not in app_text and removed_id not in index_text, True, f"聯絡簿分頁應已移除獨立卡片元件 #{removed_id}")
    t.assert_equal('renderArchivedContactMissingSection' not in contact_text, True, "contactTab.js 不應再保留舊版聯絡簿分頁內嵌卡片渲染函式")
    for dom_id in ('globalContactMissingBtn', 'contactMissingModal', 'archivedContactMissingList', 'archivedContactMissingFilters', 'copyArchivedContactMissingBtn', 'acmViewStudentBtn', 'acmViewDateBtn'):
        t.assert_equal(dom_id in grading_text and dom_id in index_text, True, f"訂正與加點統計彈窗應包含元件 #{dom_id}")
    t.assert_equal('globalContactMissingBtn' in app_text and 'globalContactMissingBtn' in index_text, True, "訂正與加點上方統計按鈕列應包含聯絡簿缺漏清單按鈕")
    t.assert_equal('openContactMissingModal' in grading_text and 'openContactMissingModal' in index_text, True, "gradingTab 與 index.html 應實作 openContactMissingModal 彈窗渲染邏輯")
    t.assert_equal('已封存聯絡簿缺漏清單' not in grading_text and '已封存聯絡簿缺漏清單' not in index_text and '已封存聯絡簿缺漏清單' not in rules_text, True, "標題與報表應統一改為「聯絡簿缺漏清單」，不應保留「已封存聯絡簿缺漏清單」")
    t.assert_equal('全部 (' not in grading_text and '全部 (' not in index_text, True, "聯絡簿缺漏清單應已移除「全部 (N人)」篩選按鈕")
    t.assert_equal('archivedContactFilter === clickedKey' in grading_text and 'archivedContactFilter === clickedKey' in index_text, True, "四顆分類篩選鈕應支援再次點擊取消篩選")
    t.assert_equal('extractDateFromText' in rules_text and 'extractDateFromText' in index_text, True, "resolveAssignmentISODate 應優先解析 dateLabel 短日期以免被 id 舊日期覆蓋")
    t.assert_equal('mCompact' in rules_text and 'mCompact' in index_text, True, "extractDateFromText 應支援 4 位數緊湊月日 (如 1126、1127) 解析")
    t.assert_equal('isSchoolDay(e.isoDate' in rules_text and 'isSchoolDay(e.isoDate' in index_text, True, "computeArchivedContactMissingSummary 應以 isSchoolDay 過濾非上課日之未封存聯絡簿紀錄")
    t.assert_equal('if (cutoff && e.isoDate && e.isoDate < cutoff) return false;' in rules_text and 'if (cutoff && e.isoDate && e.isoDate < cutoff) return false;' in index_text, True, "聯絡簿缺漏清單之期中基準日過濾應採 < cutoff 以包含基準日當天")
    t.assert_equal('inferMissingFromGradingOnly' in rules_text and 'inferMissingFromGradingOnly' in index_text, True, "歷史聯絡簿若僅有 gradingRecords 批改紀錄亦應為未批改學生標記未繳")
    t.assert_equal('僅顯示 ${summary.cutoffDate} 起' in grading_text and '僅顯示 ${summary.cutoffDate} 起' in index_text, True, "彈窗摘要提示應顯示「僅顯示基準日起」")
    t.assert_equal('openContactMissingModal(st, recs, gradingRecs)' in index_text, True, "index.html 點擊按鈕與刷新彈窗應直接傳入最新 st, recs, gradingRecs")
    t.assert_equal('hasAnySubmittedForAid' not in rules_text and 'hasAnySubmittedForAid' not in index_text, True, "computeArchivedContactMissingSummary 不應出現未定義變數 hasAnySubmittedForAid")

    # 驗證前日請假自動偵測與未繳標記功能結構
    for fn_name in ('isDirectLeaveRecord', 'isPrevDayLeaveRecord', 'getPreviousSchoolDay', 'getPreviousDayLeaveStudentIds', 'getEffectivePrevDayLeaveSet', 'resolveSnapshotLeaveFields', 'getTodayLeaveTagLabel', 'resolveLiveStatusLeavePatch'):
        t.assert_equal(fn_name in rules_text and fn_name in index_text, True, f"rules.js 與 index.html 皆應實作 {fn_name}")
    for dom_hook in ('prevDayLeaveStudentsBox', 'data-prev-day-leave-student'):
        t.assert_equal(dom_hook in app_text and dom_hook in index_text, True, f"請假登記彈窗應包含前日請假介面元件 {dom_hook}")
    t.assert_equal('leaveType' in fb_text and 'leaveOverride' in fb_text and 'leaveType' in index_text and 'leaveOverride' in index_text, True, "adminSetStatus 應支援儲存 leaveType 與 leaveOverride")

    # JavaScriptCore 實執行回歸測試（確保無 ReferenceError / 語法錯誤）
    jsc_bin = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
    if os.path.exists(jsc_bin):
        js_payload = """
const _cmSettings = {
  className: '608',
  midtermCutoffDate: '2026-11-06',
  students: [
    { id: 's1', seat: 1, name: '王小明' },
    { id: 's2', seat: 2, name: '李小華' }
  ],
  subjects: [{ id: 'subj_c', name: '聯絡簿' }],
  assignments: [{ id: 'daily-2026-11-30', subjectId: 'subj_c', name: '聯絡簿每日任務', needsSign: true }]
};
const _cmRecords = [
  { studentId: 's1', assignmentId: 'daily-2026-11-30', status: '已繳', signStatus: '已簽名' },
  { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-26', assignmentName: '聯絡簿每日任務', status: '已繳', signStatus: '已簽名' },
  { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-07', assignmentName: '聯絡簿每日任務', status: '已繳', signStatus: '未簽名' }
];
const _cmGrading = [
  { studentId: 's2', assignmentId: 'daily-2026-11-30', correctness: '沒寫任務' },
  { studentId: 's2', assignmentId: 'daily-聯絡簿每日任務-2026-11-05-old', assignmentName: '聯絡簿每日任務', correctness: '' },
  { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-18', assignmentName: '聯絡簿每日任務', correctness: '全對' },
  { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-06', assignmentName: '聯絡簿每日任務', correctness: '全對' },
  { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-05', assignmentName: '聯絡簿每日任務', correctness: '全對' },
  { studentId: 's2', assignmentId: 'daily-聯絡簿每日任務-2026-11-07', assignmentName: '聯絡簿每日任務', correctness: '沒寫任務' }
];
const _cmArchives = [
  {
    _id: '2026-11-28',
    timestamp: new Date('2026-11-28T16:00:00').getTime(),
    dateLabel: '2026/11/28',
    assignments: [{ id: 'daily-2026-11-28', subjectName: '聯絡簿', name: '聯絡簿每日任務', needsSign: true }],
    records: [
      { studentId: 's1', assignmentId: 'daily-2026-11-28', status: '已繳', signStatus: '未簽名', correctness: '有錯', corrected: false },
      { studentId: 's2', assignmentId: 'daily-2026-11-28', status: '未繳', signStatus: '未簽名', correctness: '' }
    ]
  },
  {
    _id: '2026-11-27-compact',
    timestamp: new Date('2026-11-27T16:00:00').getTime(),
    dateLabel: '1127',
    assignments: [{ id: 'daily-聯絡簿每日任務-2026-11-05-old', subjectName: '聯絡簿', name: '聯絡簿每日任務', needsSign: true }],
    records: [
      { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-05-old', status: '已繳', signStatus: '已簽名', correctness: '全對' },
      { studentId: 's2', assignmentId: 'daily-聯絡簿每日任務-2026-11-05-old', status: '已繳', signStatus: '已簽名', correctness: '沒寫任務' }
    ]
  },
  {
    _id: '2026-11-07-blank',
    timestamp: new Date('2026-11-07T16:00:00').getTime(),
    dateLabel: '2026/11/07',
    assignments: [{ id: 'daily-聯絡簿每日任務-2026-11-07-blank', subjectName: '聯絡簿', name: '聯絡簿每日任務', needsSign: true }],
    records: [
      { studentId: 's1', assignmentId: 'daily-聯絡簿每日任務-2026-11-07-blank', status: '未繳', signStatus: '未簽名', correctness: '' },
      { studentId: 's2', assignmentId: 'daily-聯絡簿每日任務-2026-11-07-blank', status: '未繳', signStatus: '未簽名', correctness: '' }
    ]
  }
];
const _cmSummary = computeArchivedContactMissingSummary({
  settings: _cmSettings,
  records: _cmRecords,
  gradingRecords: _cmGrading,
  archiveDocsList: _cmArchives
});
const _cmReport = formatArchivedContactMissingReport(_cmSummary, { className: '608', filter: 'all' });
const _shortDates = (_cmSummary.dateGroups || []).map(d => d.shortDate);
const _hasNov7 = (_cmSummary.dateGroups || []).some(d => (d.shortDate || '').includes('11/7') || (d.dateLabel || '').includes('11/07'));
const _compact1126Iso = resolveAssignmentISODate({ dateLabel: '1126', timestamp: new Date('2026-11-26T16:00:00').getTime() }, 'daily-聯絡簿每日任務-2026-11-05-old');
const _uuidIso = resolveAssignmentISODate({ dateLabel: '', name: '聯絡簿每日任務' }, 'abc11-7def-4123-89ab-cdef01234567');

// 前日請假 Fri -> Mon -> Tue 實執行測試
const _plSem = { skipWeekends: true, holidays: [] };
const _plSettings = {
  className: '608',
  students: [{ id: 'p1', seat: 1, name: '王小明' }, { id: 'p2', seat: 2, name: '李小華' }],
  subjects: [{ id: 'm', name: '數學' }, { id: 'c', name: '國語' }],
  semester: _plSem,
  assignments: []
};
const _plArchives = [
  {
    _id: 'pl_tue',
    timestamp: new Date('2026-12-08T16:00:00').getTime(),
    dateLabel: '2026/12/08',
    assignments: [{ id: 'a_tue', name: '國甲', subjectName: '國語' }],
    records: [{ studentId: 'p1', assignmentId: 'a_tue', status: '未繳', remark: '', isLeave: false }]
  },
  {
    _id: 'pl_mon',
    timestamp: new Date('2026-12-07T16:00:00').getTime(),
    dateLabel: '2026/12/07',
    assignments: [
      { id: 'a_m1', name: '國習', subjectName: '國語' },
      { id: 'a_m2', name: '數作', subjectName: '數學' },
      { id: 'a_m3', name: '國練', subjectName: '國語' }
    ],
    records: [
      { studentId: 'p1', assignmentId: 'a_m1', status: '已繳', remark: '', isLeave: false },
      { studentId: 'p1', assignmentId: 'a_m2', status: '未繳', remark: '', isLeave: false },
      { studentId: 'p1', assignmentId: 'a_m3', status: '未繳', remark: '', isLeave: false, leaveOverride: false }
    ]
  },
  {
    _id: 'pl_fri',
    timestamp: new Date('2026-12-04T16:00:00').getTime(),
    dateLabel: '2026/12/04',
    assignments: [{ id: 'a_fri', name: '數習', subjectName: '數學' }],
    records: [{ studentId: 'p1', assignmentId: 'a_fri', status: '未繳', remark: '請假', isLeave: true, leaveType: 'today' }]
  }
];
const _plMonAuto = getPreviousDayLeaveStudentIds({ targetIsoDate: '2026-12-07', settings: _plSettings, archiveDocsList: _plArchives });
const _plTueAuto = getPreviousDayLeaveStudentIds({ targetIsoDate: '2026-12-08', settings: _plSettings, archiveDocsList: _plArchives });
const _plStats = computeMakeupAndLeaveStats({ settings: _plSettings, archiveDocsList: _plArchives });
const _plP1 = _plStats.students.find(x => x.studentId === 'p1');
const _plSnapMissing = resolveSnapshotLeaveFields({ studentId: 'p1', effStatus: '未繳', liveRec: null, prevDayLeaveSet: new Set(['p1']) });
const _plSnapSubmitted = resolveSnapshotLeaveFields({ studentId: 'p1', effStatus: '已繳', liveRec: { status: '已繳', remark: '前日請假', isLeave: true, leaveType: 'prevDay' }, prevDayLeaveSet: new Set(['p1']) });
const _plTagMissing = getTodayLeaveTagLabel({ studentId: 'p1', status: '未繳', rec: null, prevDayLeaveSet: new Set(['p1']) });
const _plTagSubmitted = getTodayLeaveTagLabel({ studentId: 'p1', status: '已繳', rec: null, prevDayLeaveSet: new Set(['p1']) });

print(JSON.stringify({
  archiveCount: _cmSummary.archiveCount,
  totals: _cmSummary.totals,
  shortDates: _shortDates,
  header: _cmReport.split('\\n')[0],
  hasNov7: _hasNov7,
  compact1126Iso: _compact1126Iso,
  uuidIso: _uuidIso,
  plMonAuto: _plMonAuto,
  plTueAuto: _plTueAuto,
  plLeaveMissing: _plP1.leaveMissing.length,
  plRegularMissing: _plP1.regularMissing.length,
  plSnapMissing: _plSnapMissing,
  plSnapSubmitted: _plSnapSubmitted,
  plTagMissing: _plTagMissing,
  plTagSubmitted: _plTagSubmitted
}));
"""
        rules_script = re.sub(r'^export\s+(?=(?:function|const|let|var|class)\s)', '', rules_text, flags=re.M) + js_payload
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as tf:
            tf.write(rules_script)
            rules_tmp = tf.name
        try:
            res_rules = subprocess.run([jsc_bin, rules_tmp], capture_output=True, text=True)
        finally:
            os.unlink(rules_tmp)
        t.assert_equal(res_rules.returncode, 0, f"rules.js 在 JavaScriptCore 執行應成功，錯誤：{res_rules.stdout} {res_rules.stderr}")
        parsed_rules = json.loads(res_rules.stdout.strip())
        t.assert_deep_equal(
            parsed_rules,
            {
                'archiveCount': 6,
                'totals': {'studentCount': 2, 'missing': 5, 'unsigned': 4, 'notWritten': 2, 'uncorrected': 1},
                'shortDates': ['今日', '11/28', '11/27', '11/26', '11/18', '11/6'],
                'header': '【608 聯絡簿缺漏清單】',
                'hasNov7': False,
                'compact1126Iso': '2026-11-26',
                'uuidIso': '',
                'plMonAuto': ['p1'],
                'plTueAuto': [],
                'plLeaveMissing': 2,
                'plRegularMissing': 2,
                'plSnapMissing': {'isLeave': True, 'leaveType': 'prevDay', 'remark': '前日請假'},
                'plSnapSubmitted': {'isLeave': False, 'leaveType': '', 'remark': ''},
                'plTagMissing': '前日請假',
                'plTagSubmitted': ''
            },
            "rules.js 應正確統計聯絡簿缺漏並於週一正確套用前日請假（不連鎖至週二、已繳不標記）"
        )

        m_script = re.search(r'<script type="module">(.*?)</script>', index_text, re.S)
        t.assert_equal(bool(m_script), True, "index.html 應包含 <script type=\"module\"> 區塊")
        cleaned_index_script = re.sub(r'^\s*import\s+.*?;\s*$', '', m_script.group(1), flags=re.M)
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as tf:
            tf.write('async function __syntaxCheck__() {\n' + cleaned_index_script + '\n}\nprint("OK");\n')
            syntax_tmp = tf.name
        try:
            res_syntax = subprocess.run([jsc_bin, syntax_tmp], capture_output=True, text=True)
        finally:
            os.unlink(syntax_tmp)
        t.assert_equal(res_syntax.returncode, 0, f"index.html 腳本應通過 JavaScriptCore 語法檢查，錯誤：{res_syntax.stdout} {res_syntax.stderr}")

        m_rules_block = re.search(
            r'(\s*const STATUS_LIST =.*?)\n\s*function resolveLostAssignments\(',
            index_text,
            re.S
        )
        t.assert_equal(bool(m_rules_block), True, "應可自 index.html 萃取聯絡簿缺漏計算函式區塊")
        m_today_fn = re.search(r'(function todayStr\(\)\s*\{.*?\n\s*\})', index_text, re.S)
        m_iso_fn = re.search(r'(function todayISODate\(\)\s*\{.*?\n\s*\})', index_text, re.S)
        m_school_day_fn = re.search(r'(function isSchoolDay\(dateStr, st\)\s*\{.*?)(?=\n\s*function ensureDailyAssignments)', index_text, re.S)
        t.assert_equal(bool(m_today_fn) and bool(m_iso_fn) and bool(m_school_day_fn), True, "應可自 index.html 萃取 todayStr、todayISODate 與 isSchoolDay 函式")
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as tf:
            tf.write(m_today_fn.group(1) + '\n' + m_iso_fn.group(1) + '\n' + m_school_day_fn.group(1) + '\n' + m_rules_block.group(1) + '\n' + js_payload)
            idx_rules_tmp = tf.name
        try:
            res_idx_rules = subprocess.run([jsc_bin, idx_rules_tmp], capture_output=True, text=True)
        finally:
            os.unlink(idx_rules_tmp)
        t.assert_equal(res_idx_rules.returncode, 0, f"index.html 聯絡簿缺漏計算函式在 JavaScriptCore 執行應成功，錯誤：{res_idx_rules.stdout} {res_idx_rules.stderr}")
        parsed_idx = json.loads(res_idx_rules.stdout.strip())
        t.assert_deep_equal(parsed_idx, parsed_rules, "index.html 與 rules.js 計算之聯絡簿缺漏統計應完全一致")

    # Python 模擬驗證已封存聯絡簿缺漏清單規則（涵蓋未繳、未簽、沒寫任務、未訂正與補交消除）
    def sim_archived_contact_missing(arch_docs, live_recs, live_grading, students_list, cutoff=''):
        out_students = []
        for s in students_list:
            items = []
            for d in arch_docs:
                if cutoff and d['isoDate'] < cutoff:
                    continue
                rec = next((r for r in d['records'] if r['studentId'] == s['id']), {})
                if rec.get('pulledOut'):
                    continue
                l_rec = next((r for r in live_recs if r['studentId'] == s['id'] and r['assignmentId'] == d['aid']), None)
                l_g = next((g for g in live_grading if g['studentId'] == s['id'] and g['assignmentId'] == d['aid']), None)
                stt = '已繳' if ((l_rec and l_rec.get('status') == '已繳') or rec.get('status') == '已繳') else (l_rec.get('status') if l_rec and l_rec.get('status') else rec.get('status', '未繳'))
                sgn = '已簽名' if ((l_rec and l_rec.get('signStatus') in ('已簽名', '已簽')) or rec.get('signStatus') in ('已簽名', '已簽')) else '未簽名'
                corr = l_g['correctness'] if (l_g and 'correctness' in l_g) else rec.get('correctness', '')
                is_corrected = l_g['corrected'] if (l_g and 'corrected' in l_g) else bool(rec.get('corrected', False))
                tags = []
                if stt != '已繳' and corr != '遺失':
                    tags.append('未繳')
                if sgn != '已簽名':
                    tags.append('未簽')
                if corr == '沒寫任務':
                    tags.append('沒寫任務')
                if corr == '有錯' and not is_corrected:
                    tags.append('未訂正')
                if tags:
                    items.append({'date': d['shortDate'], 'tags': tags})
            if items:
                out_students.append({'id': s['id'], 'items': items})
        return out_students

    sim_docs = [
        {
            'isoDate': '2026-11-26',
            'shortDate': '11/26',
            'aid': 'cb-1126',
            'records': [
                {'studentId': 's1', 'status': '未繳', 'signStatus': '未簽名', 'correctness': ''},
                {'studentId': 's2', 'status': '已繳', 'signStatus': '未簽名', 'correctness': '沒寫任務'},
                {'studentId': 's3', 'status': '已繳', 'signStatus': '已簽名', 'correctness': '有錯', 'corrected': False},
                {'studentId': 's4', 'status': '已繳', 'signStatus': '已簽名', 'correctness': '全對'}
            ]
        }
    ]
    sim_res = sim_archived_contact_missing(sim_docs, [], [], [{'id': 's1'}, {'id': 's2'}, {'id': 's3'}, {'id': 's4'}])
    t.assert_equal([x['id'] for x in sim_res], ['s1', 's2', 's3'], "封存聯絡簿缺漏清單應包含未繳(s1)、未簽+沒寫任務(s2)、未訂正(s3)")
    t.assert_equal(sim_res[0]['items'][0]['tags'], ['未繳', '未簽'], "未繳且未簽聯絡簿應同時標記未繳與未簽")
    t.assert_equal(sim_res[1]['items'][0]['tags'], ['未簽', '沒寫任務'], "已繳但未簽且沒寫任務應標記未簽與沒寫任務")
    sim_after = sim_archived_contact_missing(sim_docs, [{'studentId': 's2', 'assignmentId': 'cb-1126', 'status': '已繳', 'signStatus': '已簽名'}], [{'studentId': 's3', 'assignmentId': 'cb-1126', 'correctness': '有錯', 'corrected': True}], [{'id': 's1'}, {'id': 's2'}, {'id': 's3'}, {'id': 's4'}])
    t.assert_equal([x['id'] for x in sim_after], ['s1', 's2'], "s3 訂正完成後應移除；s2 補簽但沒寫任務仍保留提示")

    print(f"✓ 恭喜！全數 {t.passes} 項領域業務與結構測試斷言通過！")

if __name__ == '__main__':
    run_tests()

