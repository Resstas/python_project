import os
import random
import time
import multiprocessing
from prettytable import PrettyTable
from math import sqrt

PHI = (1 + sqrt(5)) / 2  # золотое сечение


class Question:
    def __init__(self, text):
        self.text = text
        self.words = text.split()


class Student:
    def __init__(self, name, gender):
        self.name = name
        self.gender = gender
        self.status = "Очередь"
        self.start_time = None
        self.end_time = None
        self.examiner = None


class Examiner:
    def __init__(self, name, gender):
        self.name = name
        self.gender = gender
        self.total_students = 0
        self.failed = 0
        self.work_time = 0.0
        self.current_student = "-"


def clear_console():
    os.system('cls' if os.name == 'nt' else 'clear')



def read_file(filename):
    with open(filename, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def parse_people(lines):
    return [(line.split()[0], line.split()[1]) for line in lines]


def golden_choice(words, gender):
    probs = []
    n = len(words)
    a = 1 / PHI
    if n == 3:
        b = (1 - a) / PHI
        c = 1 - a - b
        base = [a, b, c]
    else:
        base = [a]
        rest = 1 - a
        for i in range(1, n - 1):
            p = rest / PHI if i < n - 2 else rest - (rest / PHI)
            base.append(p)
            rest -= p
        base.append(rest)

    probs = base if gender == "М" else list(reversed(base))
    return random.choices(words, weights=probs, k=1)[0]


def examiner_correct_answers(words):
    chosen = []
    for w in words:
        if not chosen or random.random() < 1/3:
            chosen.append(w)
        else:
            break
    return chosen


def examiner_process(examiner_name, shared, lock):
    start = time.time()
    while True:
        with lock:
            if not shared['queue']:
                break
            student_name = shared['queue'].pop(0)
        student = shared['students'][student_name]
        examiner_data = shared['examiners'][examiner_name]
        examiner_data['current_student'] = student_name

        student['start_time'] = time.time()
        student['examiner'] = examiner_name

        # Три вопроса
        correct_total = 0
        for _ in range(3):
            q = random.choice(shared['questions'])
            q_words = q.split()
            answer = golden_choice(q_words, student['gender'])
            correct = examiner_correct_answers(q_words)
            if answer in correct:
                correct_total += 1
            shared['question_stats'][q]['total'] += 1
            if answer in correct:
                shared['question_stats'][q]['correct'] += 1

        # Настроение экзаменатора
        mood = random.random()
        if mood < 1/8:
            passed = False
        elif mood < 1/8 + 1/4:
            passed = True
        else:
            passed = correct_total > (3 - correct_total)

        # Длительность экзамена
        duration = random.uniform(len(examiner_name) - 1, len(examiner_name) + 1)
        time.sleep(duration)

        student['end_time'] = time.time()
        student['status'] = "Сдал" if passed else "Провалил"

        examiner_data['total_students'] += 1
        if not passed:
            examiner_data['failed'] += 1
        examiner_data['work_time'] = round(time.time() - start, 2)

        with lock:
            examiner_data['current_student'] = "-"

        # После 30 сек. работы — обед
        if time.time() - start > 30:
            lunch = random.uniform(12, 18)
            time.sleep(lunch)
            start = time.time()
    return


def draw_tables(shared, start_time):
    clear_console()

    students_sorted = sorted(shared['students'].values(),
                             key=lambda s: ({"Очередь": 0, "Сдал": 1, "Провалил": 2}[s['status']], s['start_time'] or 0))

    t_students = PrettyTable(["Студент", "Статус"])
    for s in students_sorted:
        t_students.add_row([s['name'], s['status']])

    t_examiners = PrettyTable(["Экзаменатор", "Текущий студент", "Всего студентов", "Завалил", "Время работы"])
    for e in shared['examiners'].values():
        t_examiners.add_row([
            e['name'],
            e['current_student'],
            e['total_students'],
            e['failed'],
            f"{e['work_time']:.2f}"
        ])

    in_queue = len([s for s in shared['students'].values() if s['status'] == "Очередь"])
    total = len(shared['students'])
    elapsed = round(time.time() - start_time, 2)

    print(t_students)
    print(t_examiners)
    print(f"Осталось в очереди: {in_queue} из {total}")
    print(f"Время с момента начала экзамена: {elapsed}")


def main():
    multiprocessing.set_start_method('spawn')
    manager = multiprocessing.Manager()
    lock = manager.Lock()

    shared = manager.dict()
    shared['queue'] = manager.list()
    shared['students'] = manager.dict()
    shared['examiners'] = manager.dict()
    shared['questions'] = manager.list()
    shared['question_stats'] = manager.dict()

    examiners = [Examiner(n, g) for n, g in parse_people(read_file("examiners.txt"))]
    students = [Student(n, g) for n, g in parse_people(read_file("students.txt"))]
    questions = [Question(q) for q in read_file("questions.txt")]

    for s in students:
        shared['students'][s.name] = manager.dict({
            'name': s.name,
            'gender': s.gender,
            'status': s.status,
            'start_time': None,
            'end_time': None,
            'examiner': None
        })
        shared['queue'].append(s.name)

    for e in examiners:
        shared['examiners'][e.name] = manager.dict({
            'name': e.name,
            'gender': e.gender,
            'total_students': 0,
            'failed': 0,
            'work_time': 0.0,
            'current_student': "-"
        })

    for q in questions:
        shared['questions'].append(q.text)
        shared['question_stats'][q.text] = manager.dict({'correct': 0, 'total': 0})

    start_time = time.time()
    processes = [multiprocessing.Process(target=examiner_process, args=(e.name, shared, lock)) for e in examiners]

    for p in processes:
        p.start()

    while any(p.is_alive() for p in processes):
        draw_tables(shared, start_time)
        time.sleep(1)

    for p in processes:
        p.join()

    clear_console()
    students_sorted = sorted(shared['students'].values(),
                             key=lambda s: ({"Сдал": 0, "Провалил": 1}[s['status']], s['end_time'] or 0))
    t_students = PrettyTable(["Студент", "Статус"])
    for s in students_sorted:
        t_students.add_row([s['name'], s['status']])
    print(t_students)

    t_examiners = PrettyTable(["Экзаменатор", "Всего студентов", "Завалил", "Время работы"])
    for e in shared['examiners'].values():
        t_examiners.add_row([
            e['name'],
            e['total_students'],
            e['failed'],
            f"{e['work_time']:.2f}"
        ])
    print(t_examiners)

    total_time = round(time.time() - start_time, 2)
    print(f"Время с момента начала экзамена и до его завершения: {total_time}")

    # Лучшие студенты (по минимальному времени сдачи)
    passed = [s for s in shared['students'].values() if s['status'] == "Сдал"]
    if passed:
        min_time = min(s['end_time'] - s['start_time'] for s in passed if s['start_time'] and s['end_time'])
        best_students = [s['name'] for s in passed if (s['end_time'] - s['start_time']) == min_time]
        print(f"Имена лучших студентов: {', '.join(best_students)}")

    # Лучшие экзаменаторы
    best_rate = min((e['failed'] / e['total_students'] if e['total_students'] > 0 else 1) for e in shared['examiners'].values())
    best_examiners = [e['name'] for e in shared['examiners'].values() if e['total_students'] > 0 and (e['failed'] / e['total_students']) == best_rate]
    print(f"Имена лучших экзаменаторов: {', '.join(best_examiners)}")

    # Студенты, которых отчислят
    failed = [s for s in shared['students'].values() if s['status'] == "Провалил" and s['end_time']]
    if failed:
        min_fail_time = min(s['end_time'] for s in failed)
        expelled = [s['name'] for s in failed if s['end_time'] == min_fail_time]
        print(f"Имена студентов, которых после экзамена отчислят: {', '.join(expelled)}")

    # Лучшие вопросы
    max_correct = max((v['correct'] for v in shared['question_stats'].values()), default=0)
    best_questions = [q for q, v in shared['question_stats'].items() if v['correct'] == max_correct]
    print(f"Лучшие вопросы: {', '.join(best_questions)}")

    # Удался ли экзамен
    success_rate = len(passed) / len(shared['students'])
    print(f"Вывод: экзамен {'удался' if success_rate > 0.85 else 'не удался'}")


if __name__ == "__main__":
    main()
