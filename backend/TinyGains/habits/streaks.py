from datetime import timedelta


def calculate_streak(showed_up_dates, today):
    """Count the days in a row the person showed up. The 'never miss twice' rule:

    - One missed day does not break the streak (it is just a gap in the calendar).
    - Two missed days in a row reset it to 0.
    - Today is never held against you: if you have not checked in yet, the day is
      still going, so the streak is counted up to yesterday.
    """
    dates = {day for day in showed_up_dates if day <= today}
    if not dates:
        return 0

    earliest = min(dates)
    count = 1 if today in dates else 0

    day = today - timedelta(days=1)
    missed_in_a_row = 0

    while day >= earliest:
        if day in dates:
            count += 1
            missed_in_a_row = 0
        else:
            missed_in_a_row += 1
            if missed_in_a_row >= 2:
                break
        day -= timedelta(days=1)

    return count