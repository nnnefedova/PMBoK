"""Transparent user-entered WHAT-IF calculation; not verified historical costs."""
from __future__ import annotations
from dataclasses import dataclass, asdict
import math


@dataclass(frozen=True)
class ScenarioInputs:
    academic_hours: float
    students: int
    capacity: int
    instructor_rate_per_hour: float
    instructor_hours: float
    other_fixed_costs: float
    marketing_costs: float
    variable_cost_per_student: float
    target_margin: float
    price_per_hour_per_person: float


def calculate_scenario(s: ScenarioInputs) -> dict:
    """Calculate hypothetical per-person course economics at 45-min academic hours.

    The educator cost is treated as a fixed group expense. Price and duration
    are per student. No prediction of paid enrollments is made.
    """
    values=asdict(s)
    for k,v in values.items():
        if not isinstance(v,(int,float)) or not math.isfinite(v):
            raise ValueError(f'{k}: требуется конечное число')
    if s.students <=0 or s.capacity<=0 or s.students>s.capacity:
        raise ValueError('Количество слушателей должно быть от 1 до вместимости группы')
    if s.academic_hours<=0 or s.instructor_hours<0:
        raise ValueError('Продолжительность программы должна быть положительной')
    # Совокупные преподавательские часы могут превышать часы курса, если несколько преподавателей.
    if not 0<=s.target_margin<1:
        raise ValueError('Целевая маржинальность должна быть от 0 до 100% (не включая 100%)')
    for k in ('instructor_rate_per_hour','other_fixed_costs','marketing_costs','variable_cost_per_student','price_per_hour_per_person'):
        if values[k]<0:raise ValueError(f'{k} не может быть отрицательным')
    teacher_cost=s.instructor_rate_per_hour*s.instructor_hours
    fixed_cost=teacher_cost+s.other_fixed_costs+s.marketing_costs
    total_cost=fixed_cost+s.variable_cost_per_student*s.students
    revenue=s.price_per_hour_per_person*s.academic_hours*s.students
    profit=revenue-total_cost
    required_price=total_cost/(s.academic_hours*s.students*(1-s.target_margin))
    contribution=s.price_per_hour_per_person*s.academic_hours-s.variable_cost_per_student
    break_even=math.ceil(fixed_cost/contribution) if contribution>0 else None
    margin=profit/revenue if revenue>0 else None
    return {'price_per_hour_per_person':s.price_per_hour_per_person,
            'academic_hours':s.academic_hours,'students':s.students,'capacity':s.capacity,
            'full_price_per_person':s.price_per_hour_per_person*s.academic_hours,
            'instructor_cost':teacher_cost,'fixed_costs_total':fixed_cost,
            'variable_costs_total':s.variable_cost_per_student*s.students,
            'total_cost':total_cost,'revenue':revenue,'profit':profit,'margin':margin,
            'required_price_for_target_margin':required_price,
            'break_even_students':break_even,
            'break_even_feasible_within_capacity':break_even is not None and break_even<=s.capacity,
            'meets_target_margin':margin is not None and margin+1e-10>=s.target_margin,
            'status':'SCENARIO_ONLY','input_origin':'USER_ASSUMPTIONS','is_sales_forecast':False}
