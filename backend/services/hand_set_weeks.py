"""
Hand-set weeks — a week written in Python, not by the LLM.

The 2026-11-02 week holds the Nov 8 half-marathon trial that decides the
full vs the 21K on Dec 13 (pass <= 1:37:30 at altitude). The engine only
knew it as "42 km this week" (RUN_KM_PLAN), so the generated plan put a
150-min easy long run on Sunday, a 60-min tempo on Saturday and heavy legs
on Friday — the trial wasn't in it at all. Alex, 2026-11-03: "confío más
en ti que en la IA de la app." The week below is the one agreed in chat.

A hand-set week skips generation and the volume gate (the gate audits LLM
output; it would trim a 48 km week to the 42 km cap) but still runs the
ungated write pipeline: constraint_enforcer, the long-run day, the zone,
pace, distance and fuel stamps. Trial-paced workouts carry their own
pace_target — pace_enforcer classifies them as "trial", a band the pace
model doesn't have, so the stamp leaves them alone.

The 2026-11-09 week is the 55 km marathon week around the 27 km long run.
The trial stopped at 8.2 km and Alex chose not to retest (2026-11-09): "I
need to get ready for the marathon."

The 2026-11-16 week was the LLM's until Wednesday. Alex, 2026-11-18, asked
for a marathon-pace finish on Sunday's long run: the generated week had 5
minutes at marathon pace in total, three weeks from a sub-3:20 attempt.
That makes Sunday the week's second hard session, so Friday's tempo is an
easy run. Wednesday's reps are written one by one so the watch targets
tempo pace (the generated step said interval pace, its pace_target said
tempo). The second swim is back: the swim enforcer had cut two of three.
On Sunday the easy part is a warm-up step on purpose: the watch puts the
marathon pace target on every MAIN section of a marathon-pace run.

The 2026-11-23 week follows a 60 km week whose long run went to 30 km at
163 bpm, and a right shoulder that hurt through it. The generated week had
a tempo run on Tuesday, two days later, and a Thursday session titled
cruise intervals, described as marathon pace and stamped at tempo pace.
Alex, 2026-11-23, in three steps: first 60 km with no marathon pace
("sería mucho estrés a tan solo dos semanas"), then, asking what the taper
literature says (hold intensity, cut volume: Bosquet 2007), "pon 4x8 a ritmo
maratón y bájala a 57". So: easy to Wednesday, 4 x 8 min at marathon pace on
Thursday, about 57 km, and the last long run is 2 hours steady, with no
fast finish. No swims and no pressing: the shoulder (shoulder_guard).

The 2026-11-30 week is two weeks from the race. The generated week put the
marathon-pace run on Monday, the day after an 18 km long run at 165 bpm,
had no long run (longest 55 min against the 75 the phase asks for, a gate
warning that shipped anyway) and came to 35.6 km. Alex, 2026-11-30: "sí
hazlo a mano". Easy Monday, 3 x 8 min at marathon pace on Thursday, 75 min
on Sunday morning, about 38 km. The goal is sub-3:30 since that day; the
week before he ran the marathon-pace reps at 4:30/km and 174-183 bpm, so
the notes hold him to heart rate.

The 2026-12-07 week is race week (Monterrey, Sunday Dec 13, 6:45 AM, goal
sub-3:30). The generated week read a 34 km taper week as "missed the entire
previous week" and wrote 78-min runs on Monday and Tuesday and 64 min on
Thursday, 35 km of easy running before the race; the race itself, titled
"Marathon", was stamped at easy pace (6:03-6:42/km, 294 min). Four gate
warnings shipped with it. Written here instead: short easy runs, a last
touch of marathon pace on Wednesday, a shakeout on Saturday, and the race
as one marathon-pace block so the stamp gives it the goal pace.

Mid-week replans, adapt-today and triage still go through the LLM for the
days they rewrite.
"""
import copy
from datetime import date

EASY_HR = "140-155 bpm"
TRIAL_PACE = "4:35-4:40/km"


def _rest(summary, rationale, coach_note):
    return {
        "summary": summary,
        "workouts": [{"sport": "rest", "title": "Rest", "steps": [],
                      "total_time": "00:00", "hr_target": "--", "muscle_groups": []}],
        "rationale": rationale,
        "coach_note": coach_note,
    }


def _strength(summary_groups, main, minutes=40):
    return {"sport": "strength", "title": "Maintenance",
            "steps": [
                {"type": "warmup", "duration": "05:00", "zone": 1,
                 "description": "Band activation"},
                {"type": "main", "duration": f"{minutes - 10}:00", "zone": 2,
                 "description": main},
                {"type": "cooldown", "duration": "05:00", "zone": 1,
                 "description": "Stretch"},
            ],
            "total_time": f"{minutes} min", "hr_target": "--",
            "muscle_groups": summary_groups}


def _easy(minutes, strides=False):
    steps = [{"type": "main", "duration": f"{minutes - (4 if strides else 0)}:00",
              "zone": 2, "description": "Easy, conversational"}]
    if strides:
        steps.append({"type": "main", "duration": "04:00", "zone": 3,
                      "description": "4 x 20 s strides, 40 s easy jog between"})
    return steps


def _swim():
    return {"sport": "swimming", "title": "Technique Session",
            "steps": [
                {"type": "warmup", "duration": "05:00", "zone": 1,
                 "description": "Easy laps, any stroke, rest at the wall when you need it"},
                {"type": "main", "duration": "20:00", "zone": 2,
                 "description": "Technique drills and relaxed laps. Rest between lengths; never out of breath"},
                {"type": "cooldown", "duration": "05:00", "zone": 1,
                 "description": "Easy laps"},
            ],
            "total_time": "30 min", "hr_target": "--", "muscle_groups": []}


def _cruise_reps(count):
    steps = [{"type": "warmup", "duration": "12:00", "zone": 1,
              "description": "Easy jog, then 4 x 100 m strides"}]
    for _ in range(count):
        steps.append({"type": "main", "duration": "04:00", "zone": 4,
                      "description": "At tempo pace"})
        steps.append({"type": "recovery", "duration": "02:00", "zone": 1,
                      "description": "Easy jog"})
    steps.append({"type": "cooldown", "duration": "08:00", "zone": 1,
                  "description": "Easy jog"})
    return steps


def _mp_reps(count, cooldown="Easy jog"):
    steps = [{"type": "warmup", "duration": "15:00", "zone": 1, "description": "Easy jog"}]
    for i in range(count):
        steps.append({"type": "main", "duration": "08:00", "zone": 3,
                      "description": "At marathon pace"})
        if i < count - 1:
            steps.append({"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"})
    steps.append({"type": "cooldown", "duration": "10:00", "zone": 1, "description": cooldown})
    return steps


SHOULDER_GYM = ("Legs and core, 2 sets: split squats or lunges, Romanian deadlifts, "
                "calf raises, plank, side plank. No press, bench, dips or pull-ups.")


HAND_SET_WEEKS = {
    date(2026, 11, 2): {
        "week_summary": {
            "focus": "Half-marathon trial week: fresh legs for Sunday",
            "rationale": (
                "Sunday's 21.1 km trial decides the full vs the 21K on Dec 13: "
                "pass is 1:37:30 or faster (4:37/km) at altitude. Last week was "
                "50.7 km with a 20.1 km long run, so the job now is to arrive fresh: "
                "one short session at trial pace on Wednesday, easy running around "
                "it, no heavy legs after Tuesday."
            ),
        },
        "days": {
            "Monday": _rest(
                "Rest — 20k steps walking",
                "No session; the walk is light load and needs no make-up.",
                "",
            ),
            "Tuesday": {
                "summary": "Easy 35 min + strides, light strength",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(35, strides=True), "total_time": "35 min",
                     "hr_target": EASY_HR, "muscle_groups": [], "distance_km": 5.3},
                    {"sport": "strength", "title": "Maintenance",
                     "steps": [
                         {"type": "warmup", "duration": "05:00", "zone": 1,
                          "description": "Band activation"},
                         {"type": "main", "duration": "30:00", "zone": 2,
                          "description": ("Upper: bench, overhead press, rows, pull-ups, 2 sets. "
                                          "Light legs: goblet squat 2 x 8, calf raises 2 x 12. "
                                          "No deadlifts or lunges, nothing to failure.")},
                         {"type": "cooldown", "duration": "05:00", "zone": 1,
                          "description": "Stretch"},
                     ],
                     "total_time": "40 min", "hr_target": "--",
                     "muscle_groups": ["chest", "shoulders", "back", "arms", "legs"]},
                ],
                "rationale": "Last leg work before the trial, light enough to leave no soreness by Sunday.",
                "coach_note": "Moderate weights, stop two reps short of failure.",
            },
            "Wednesday": {
                "summary": "3 x 2 km at trial pace",
                "workouts": [
                    {"sport": "running", "title": "Trial Pace Intervals",
                     "steps": [
                         {"type": "warmup", "duration": "15:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "09:15", "zone": 4,
                          "description": "2 km at 4:35-4:40/km"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "09:15", "zone": 4,
                          "description": "2 km at 4:35-4:40/km"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "09:15", "zone": 4,
                          "description": "2 km at 4:35-4:40/km"},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog"},
                     ],
                     "total_time": "57 min", "hr_target": "160-172 bpm",
                     "muscle_groups": [], "distance_km": 10.3,
                     "pace_target": TRIAL_PACE},
                ],
                "rationale": "One rehearsal of Sunday's pace at altitude, four days out: enough to calibrate, too short to tire.",
                "coach_note": "Hit 4:37, not faster. Note your HR on the third rep; it's your best guide for Sunday.",
            },
            "Thursday": _rest(
                "Rest",
                "Wednesday's treadmill broke one rep in, so the trial-pace work moves to Friday as pick-ups.",
                "Nothing, or an easy 20-30 min swim. Your calf and hip routine is fine today.",
            ),
            # Wednesday's reps didn't happen (the treadmill broke, 2026-11-05):
            # Friday carries a short taste of trial pace instead.
            "Friday": {
                "summary": "Easy 30 min with 3 x 1 min at trial pace",
                "workouts": [
                    {"sport": "running", "title": "Trial Pace Pick-ups",
                     "steps": [
                         {"type": "warmup", "duration": "12:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "01:00", "zone": 3,
                          "description": "Pick-up at 4:37/km (13.0 km/h on a treadmill)"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "01:00", "zone": 3,
                          "description": "Pick-up at 4:37/km (13.0 km/h on a treadmill)"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "01:00", "zone": 3,
                          "description": "Pick-up at 4:37/km (13.0 km/h on a treadmill)"},
                         {"type": "cooldown", "duration": "11:00", "zone": 1,
                          "description": "Easy jog"},
                     ],
                     "total_time": "30 min", "hr_target": EASY_HR,
                     "muscle_groups": [], "distance_km": 4.7,
                     "pace_target": "6:19-7:00/km easy · pick-ups 4:37/km"},
                ],
                "rationale": "Wednesday's reps were lost to the treadmill. One minute at a time two days out tunes the pace without tiring the legs.",
                "coach_note": ("On a treadmill, go by the machine's speed, not the watch. Note your HR at the end "
                               "of the third pick-up. No leg work in the gym from here to Sunday."),
            },
            "Saturday": {
                "summary": "Shakeout 20 min + strides",
                "workouts": [
                    {"sport": "running", "title": "Strides/Openers",
                     "steps": _easy(20, strides=True), "total_time": "20 min",
                     "hr_target": EASY_HR, "muscle_groups": [], "distance_km": 3.0},
                ],
                "rationale": "Loosens the legs the day before; the strides wake them up without cost.",
                "coach_note": "Very easy. Big carb dinner, early night.",
            },
            "Sunday": {
                "summary": "Half-marathon trial: 21.1 km, goal 1:37:30",
                "workouts": [
                    {"sport": "running", "title": "Half Marathon Time Trial",
                     "steps": [
                         {"type": "warmup", "duration": "15:00", "zone": 1,
                          "description": "Easy jog, then 4 x 20 s strides"},
                         {"type": "main", "duration": "97:30", "zone": 4,
                          "description": ("21.1 km. Km 1-5 at 4:40-4:42, km 6-15 at 4:37, "
                                          "last 6 km whatever is left. HR at or under 170 through km 5.")},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog or walk"},
                     ],
                     "total_time": "123 min", "hr_target": "160-175 bpm",
                     "muscle_groups": [], "distance_km": 24.7,
                     "pace_target": "4:37/km (goal 1:37:30)"},
                ],
                "rationale": "Pass at 1:37:30 or faster -> the full on Dec 13 and the 27 km long run next Sunday. Slower -> race the 21K.",
                "coach_note": ("Don't start fast. If 4:40 already costs 172+ bpm by km 5, today isn't a 1:37 day; "
                               "run it steady and we decide on the data. Gel before the start, at km 7 and at km 14."),
            },
        },
    },
    date(2026, 11, 9): {
        "week_summary": {
            "focus": "Marathon week: 55 km around the 27 km long run",
            "rationale": (
                "The half trial stopped at 8.2 km and there is no retest: the "
                "build goes on. Easy days up front, one marathon-pace session "
                "on Thursday, a rest day, then the longest run of the cycle "
                "on Sunday."
            ),
        },
        "days": {
            "Monday": _rest("Rest", "The day after Sunday's trial.", ""),
            "Tuesday": {
                "summary": "Easy 40 min, upper-body gym",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(40), "total_time": "40 min",
                     "hr_target": EASY_HR, "muscle_groups": [], "distance_km": 6.1},
                    _strength(["chest", "shoulders", "back", "arms"],
                              "Upper: bench, overhead press, rows, pull-ups, 2 sets."),
                ],
                "rationale": "Back to running gently after Sunday.",
                "coach_note": "If your legs still feel bad, cut it to 30 minutes.",
            },
            "Wednesday": {
                "summary": "Easy 50 min, legs in the gym",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(50), "total_time": "50 min",
                     "hr_target": EASY_HR, "muscle_groups": [], "distance_km": 7.6},
                    _strength(["legs"],
                              "Squats, Romanian deadlifts, calf raises, 2 sets, "
                              "moderate weight, nothing to failure."),
                ],
                "rationale": "Legs come back this week, four days before the long run.",
                "coach_note": "Run first, gym after if you do both close together.",
            },
            "Thursday": {
                "summary": "3 x 8 min at marathon pace",
                "workouts": [
                    {"sport": "running", "title": "Marathon Pace Intervals",
                     "steps": [
                         {"type": "warmup", "duration": "15:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "08:00", "zone": 3,
                          "description": "At marathon pace"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "08:00", "zone": 3,
                          "description": "At marathon pace"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "08:00", "zone": 3,
                          "description": "At marathon pace"},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog"},
                     ],
                     "total_time": "53 min", "hr_target": "160-168 bpm",
                     "muscle_groups": [], "distance_km": 9.4},
                ],
                "rationale": "The week's one hard session, at the pace the marathon asks for.",
                "coach_note": "If your legs are still bad, make it an easy run. On a treadmill, go by the machine's speed.",
            },
            "Friday": _rest("Rest", "Fresh legs for the weekend.", "Your calf and hip routine is fine today."),
            "Saturday": {
                "summary": "Easy 35 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(35), "total_time": "35 min",
                     "hr_target": EASY_HR, "muscle_groups": [], "distance_km": 5.3},
                ],
                "rationale": "Keeps the legs moving the day before the long run.",
                "coach_note": "Very easy. Big carb dinner, early night.",
            },
            "Sunday": {
                "summary": "Long run: 27 km",
                "workouts": [
                    {"sport": "running", "title": "Long Run",
                     "steps": [
                         {"type": "warmup", "duration": "10:00", "zone": 1,
                          "description": "Very easy jog"},
                         {"type": "main", "duration": "147:00", "zone": 2,
                          "description": "Steady at long-run pace"},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog or walk"},
                     ],
                     "total_time": "167 min", "hr_target": "142-159 bpm",
                     "muscle_groups": [], "distance_km": 27.0},
                ],
                "rationale": "The longest run of the marathon build.",
                "coach_note": "Start slower than you want to. Practice your race gels.",
            },
        },
    },
    date(2026, 11, 16): {
        "week_summary": {
            "focus": "Peak week: about 58 km, with marathon pace inside the long run",
            "rationale": (
                "The last big week before the taper. Two hard sessions: tempo "
                "reps on Wednesday and Sunday's long run, which ends with 9 km "
                "at marathon pace. Everything else is easy, with two short swims."
            ),
        },
        "days": {
            "Monday": {
                "summary": "Easy 45 min, light upper-body gym",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(45), "total_time": "45 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                    _strength(["chest", "shoulders", "back"],
                              "Upper: bench, overhead press, rows, light.", minutes=30),
                ],
                "rationale": "The day after the 27 km long run.",
                "coach_note": "",
            },
            "Tuesday": _rest("Rest", "The week's full rest day.", ""),
            "Wednesday": {
                "summary": "6 x 4 min at tempo pace",
                "workouts": [
                    {"sport": "running", "title": "Cruise Intervals",
                     "steps": _cruise_reps(6), "total_time": "56 min",
                     "hr_target": "165-175 bpm", "muscle_groups": []},
                ],
                "rationale": "Threshold work, the week's first hard session.",
                "coach_note": ("Run the reps by pace: the watch's heart rate lags on 4 minutes. "
                               "Check it at the end of each rep; over 175, slow the next one a little."),
            },
            "Thursday": {
                "summary": "Legs in the gym, easy swim",
                "workouts": [
                    _strength(["legs"], "Squats, deadlifts, lunges, 2 sets."),
                    _swim(),
                ],
                "rationale": "The last leg session before Sunday, three days out.",
                "coach_note": "Nothing to failure.",
            },
            "Friday": {
                "summary": "Easy 55 min, easy swim",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(55), "total_time": "55 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                    _swim(),
                ],
                "rationale": "Easy, not tempo: Sunday's marathon-pace finish is the second hard session.",
                "coach_note": "",
            },
            "Saturday": {
                "summary": "Easy 50 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(50), "total_time": "50 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Keeps the legs moving the day before the long run.",
                "coach_note": "Very easy. Big carb dinner, early night.",
            },
            "Sunday": {
                "summary": "Long run: 98 min easy, then 42 min at marathon pace",
                "workouts": [
                    {"sport": "running", "title": "Marathon Pace Long Run",
                     "steps": [
                         {"type": "warmup", "duration": "98:00", "zone": 2,
                          "description": "Easy and steady, the same effort as last Sunday"},
                         {"type": "main", "duration": "42:00", "zone": 3,
                          "description": "At marathon pace, about 9 km"},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog or walk"},
                     ],
                     "total_time": "150 min", "hr_target": "160-170 bpm",
                     "muscle_groups": []},
                ],
                "rationale": "The race rehearsal: marathon pace on legs that already have 16 km in them.",
                "coach_note": ("Hold back in the easy part. Race breakfast, race gels, same timing as race day. "
                               "If marathon pace isn't there after 10 minutes, finish easy; no forcing it."),
            },
        },
    },
    date(2026, 11, 23): {
        "week_summary": {
            "focus": "Easy after the 30 km, one marathon-pace session, the last long run",
            "rationale": (
                "Last week was 60 km with a 30 km long run. Three easy days "
                "first, then the week's one hard session on Thursday: 4 x 8 min "
                "at marathon pace. Sunday is the last long run, 2 hours, steady."
            ),
        },
        "days": {
            "Monday": {
                "summary": "Recovery jog, 20 min",
                "workouts": [
                    {"sport": "running", "title": "Recovery Run",
                     "steps": [{"type": "main", "duration": "20:00", "zone": 1,
                                "description": "Very easy, or walk if the legs ask for it"}],
                     "total_time": "20 min", "hr_target": "130-145 bpm", "muscle_groups": []},
                ],
                "rationale": "The day after 30 km.",
                "coach_note": "Skipping it is fine.",
            },
            "Tuesday": {
                "summary": "Easy 50 min, gym without pressing",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(50), "total_time": "50 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                    _strength(["legs"], SHOULDER_GYM, minutes=30),
                ],
                "rationale": "Easy, not tempo: two days after 30 km a hard run costs more than it gives.",
                "coach_note": "Arms low and loose. If the shoulder hurts while running, tell the coach.",
            },
            "Wednesday": {
                "summary": "Easy 55 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(55), "total_time": "55 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "One more easy day before Thursday.",
                "coach_note": "",
            },
            "Thursday": {
                "summary": "4 x 8 min at marathon pace, gym without pressing",
                "workouts": [
                    {"sport": "running", "title": "Marathon Pace Intervals",
                     "steps": _mp_reps(4), "total_time": "63 min",
                     "hr_target": "160-168 bpm", "muscle_groups": []},
                    _strength(["legs"], SHOULDER_GYM, minutes=30),
                ],
                "rationale": "The week's one hard session: a taper keeps the intensity and drops the volume. Gym on the hard day, so Friday is a real rest.",
                "coach_note": "Run the reps by pace, not heart rate. If the first one feels like a fight, make it 3.",
            },
            "Friday": _rest("Rest", "Fresh legs for the weekend.", ""),
            "Saturday": {
                "summary": "Easy 40 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(40), "total_time": "40 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Keeps the legs moving the day before the long run.",
                "coach_note": "Very easy. Big carb dinner, early night.",
            },
            "Sunday": {
                "summary": "Last long run: 2 hours, steady",
                "workouts": [
                    {"sport": "running", "title": "Long Run",
                     "steps": [
                         {"type": "warmup", "duration": "10:00", "zone": 1,
                          "description": "Very easy jog"},
                         {"type": "main", "duration": "100:00", "zone": 2,
                          "description": "Steady at long-run pace"},
                         {"type": "cooldown", "duration": "10:00", "zone": 1,
                          "description": "Easy jog or walk"},
                     ],
                     "total_time": "120 min", "hr_target": "142-159 bpm",
                     "muscle_groups": []},
                ],
                "rationale": "Two weeks out: the last long run, and it stops at 2 hours. More distance now only adds fatigue.",
                "coach_note": "Stop at 2 hours even if you feel great. Race breakfast and race gels, same timing as race day.",
            },
        },
    },
    date(2026, 11, 30): {
        "week_summary": {
            "focus": "Two weeks out: about 38 km, one marathon-pace session",
            "rationale": (
                "The three big weeks are done (57, 60 and 55 km). This week "
                "drops to about 38 km and keeps one hard session: 3 x 8 min "
                "at marathon pace on Thursday. Sunday is 75 minutes easy, in "
                "the morning, as a rehearsal of race morning."
            ),
        },
        "days": {
            "Monday": {
                "summary": "Easy 40 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(40), "total_time": "40 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "The day after 18 km at 165 bpm: easy, not marathon pace.",
                "coach_note": "Slow on purpose. Under 150 bpm the whole way.",
            },
            "Tuesday": {
                "summary": "Easy 40 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(40), "total_time": "40 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "A second easy day before the rest day.",
                "coach_note": "Your calf and hip routine is fine today.",
            },
            "Wednesday": _rest("Rest", "Fresh legs for Thursday.", ""),
            "Thursday": {
                "summary": "3 x 8 min at marathon pace",
                "workouts": [
                    {"sport": "running", "title": "Marathon Pace Intervals",
                     "steps": _mp_reps(3, cooldown="Easy jog, then 4 x 20 s strides"),
                     "total_time": "53 min",
                     "hr_target": "160-168 bpm", "muscle_groups": []},
                ],
                "rationale": "The week's one hard session: the taper keeps the intensity and drops the volume.",
                "coach_note": ("Run the reps by heart rate: 160-168. Last week they went at 174-183, "
                               "which is threshold, not marathon effort. Over 170, slow down."),
            },
            "Friday": {
                "summary": "Easy 35 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(35), "total_time": "35 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Easy the day after the session.",
                "coach_note": "",
            },
            "Saturday": _rest("Rest", "Fresh legs for Sunday.", "Carb dinner, early night."),
            "Sunday": {
                "summary": "Long run: 75 min easy, in the morning",
                "workouts": [
                    {"sport": "running", "title": "Long Run",
                     "steps": [
                         {"type": "warmup", "duration": "10:00", "zone": 1,
                          "description": "Very easy jog"},
                         {"type": "main", "duration": "60:00", "zone": 2,
                          "description": "Steady at long-run pace"},
                         {"type": "cooldown", "duration": "05:00", "zone": 1,
                          "description": "Easy jog or walk"},
                     ],
                     "total_time": "75 min", "hr_target": "142-159 bpm",
                     "muscle_groups": []},
                ],
                "rationale": "One week out: long enough to keep the habit, short enough to cost nothing.",
                "coach_note": ("Run it in the morning, as close to 6:45 as you can, with your race "
                               "breakfast. Stay under 160 bpm; last Sunday drifted to 175."),
            },
        },
    },
    date(2026, 12, 7): {
        "week_summary": {
            "focus": "Race week: short and easy, the marathon on Sunday",
            "rationale": (
                "The work is done. This week only keeps the legs moving: "
                "about 17 km of short easy runs, 10 minutes at marathon pace "
                "on Wednesday so the pace feels familiar, and a shakeout on "
                "Saturday. Sunday is the Monterrey Marathon, 6:45 AM."
            ),
        },
        "days": {
            "Monday": _rest("Rest", "Gym only; no run.", ""),
            "Tuesday": {
                "summary": "Easy 30 min with strides",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(30, strides=True), "total_time": "30 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Short and easy; the strides keep the legs quick.",
                "coach_note": "Run it in the morning if you can. No leg work in the gym from here to Sunday.",
            },
            "Wednesday": {
                "summary": "2 x 5 min at marathon pace",
                "workouts": [
                    {"sport": "running", "title": "Marathon Pace Intervals",
                     "steps": [
                         {"type": "warmup", "duration": "15:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "05:00", "zone": 3,
                          "description": "At marathon pace"},
                         {"type": "recovery", "duration": "02:00", "zone": 1,
                          "description": "Easy jog"},
                         {"type": "main", "duration": "05:00", "zone": 3,
                          "description": "At marathon pace"},
                         {"type": "cooldown", "duration": "08:00", "zone": 1,
                          "description": "Easy jog"},
                     ],
                     "total_time": "35 min", "hr_target": "160-168 bpm",
                     "muscle_groups": []},
                ],
                "rationale": "The last touch of race pace: enough to remember it, too short to tire.",
                "coach_note": "Ten minutes, no more. It should feel easy; if it doesn't, jog it.",
            },
            "Thursday": _rest("Rest", "Fresh legs for Sunday.",
                              "Your calf and hip routine is fine, gently. Start the carbs today."),
            "Friday": {
                "summary": "Easy 25 min",
                "workouts": [
                    {"sport": "running", "title": "Easy Run",
                     "steps": _easy(25), "total_time": "25 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Keeps the legs moving two days out.",
                "coach_note": "Carbs high, water and salt. Early night: this is the sleep that counts.",
            },
            "Saturday": {
                "summary": "Shakeout 15 min with strides",
                "workouts": [
                    {"sport": "running", "title": "Shakeout",
                     "steps": _easy(15, strides=True), "total_time": "15 min",
                     "hr_target": EASY_HR, "muscle_groups": []},
                ],
                "rationale": "Loosens the legs the day before.",
                "coach_note": "Lay out your kit and gels. Carb dinner, early, nothing new.",
            },
            "Sunday": {
                "summary": "Monterrey Marathon, 6:45 AM: goal sub-3:30",
                "workouts": [
                    {"sport": "running", "title": "Monterrey Marathon (Marathon Pace)",
                     "steps": [
                         {"type": "main", "duration": "210:00", "zone": 3,
                          "description": "42.195 km at marathon pace"},
                     ],
                     "total_time": "210 min", "hr_target": "160-168 bpm",
                     "muscle_groups": []},
                ],
                "rationale": "The race. Sub-3:30 is 4:59 per km.",
                "coach_note": ("Start at 5:00-5:05 per km and hold it to km 30; nothing faster before that, "
                               "however good you feel. Heart rate under 168 until then. After km 30, "
                               "whatever is left. Race breakfast by 4:30, a 10-minute jog before the start."),
            },
        },
    },
}


def hand_set_week(monday: date) -> dict | None:
    """A fresh copy of the hand-set plan for the week starting `monday`, or
    None when the week is the LLM's to write."""
    week = HAND_SET_WEEKS.get(monday)
    return copy.deepcopy(week) if week else None
