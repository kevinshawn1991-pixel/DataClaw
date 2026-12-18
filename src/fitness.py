"""Download Free Exercise DB and export full instructions with Chinese filters."""
import csv
import json
from pathlib import Path
from urllib.request import urlopen

SOURCE = 'https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json'
LABELS = dict(zip(
    'strength stretching plyometrics powerlifting olympic_weightlifting cardio strongman beginner intermediate expert body_only barbell other dumbbell cable machine kettlebells bands medicine_ball exercise_ball foam_roll e-z_curl_bar quadriceps shoulders abdominals chest hamstrings triceps biceps lats middle_back calves lower_back forearms glutes traps adductors neck abductors'.split(),
    '力量训练 拉伸 增强式训练 力量举 奥举 有氧 大力士 初级 中级 高级 徒手 杠铃 其他 哑铃 绳索 固定器械 壶铃 弹力带 药球 健身球 泡沫轴 曲杆 股四头肌 肩部 腹肌 胸部 腘绳肌 肱三头肌 肱二头肌 背阔肌 中背 小腿 下背 前臂 臀肌 斜方肌 内收肌群 颈部 外展肌群'.split(), strict=True))


def label(value):
    return LABELS.get(value.replace(' ', '_'), value)


def export(rows, folder):
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('数据为空或有重复 ID')
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'fitness.csv').open('w', encoding='utf-8-sig', newline='') as table, (
        folder / 'fitness.jsonl').open('w', encoding='utf8') as full:
        writer = csv.writer(table)
        writer.writerow(['ID', '动作原名', '分类', '难度', '器械', '主要肌群', '辅助肌群', '完整步骤（英文）', '数据源'])
        for row in rows:
            steps = [s for s in row['instructions'] if s.strip()]
            text = '\n'.join(f'{i}. {s}' for i, s in enumerate(steps, 1))
            writer.writerow([row['id'], row['name'],
                             *(label(row[k]) for k in ('category', 'level', 'equipment')),
                             *('、'.join(map(label, row[k])) for k in ('primaryMuscles', 'secondaryMuscles')),
                             text or '原数据缺失', SOURCE])
            full.write(json.dumps(dict(row, source=SOURCE), ensure_ascii=False) + '\n')


if __name__ == '__main__':
    with urlopen(SOURCE, timeout=30) as response:
        export(json.load(response), Path('data'))
