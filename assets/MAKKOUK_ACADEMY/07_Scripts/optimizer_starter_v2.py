"""Mini production-mix exercise with exhaustive reference and optional OR-Tools."""
# Fictional products A and B: contribution margin 40 and 30 EGP; machine time 2 and 1 hours.
# Workforce hours: 1 and 2 hours; both resources are capped at 8 hours.
# Maximize 40*A+30*B subject to 2*A+B<=8 and A+2*B<=8, A,B non-negative integers.

def exhaustive():
    viable=[(40*a+30*b,a,b) for a in range(9) for b in range(9) if 2*a+b<=8 and a+2*b<=8]
    return max(viable)

def solve_ortools():
    from ortools.sat.python import cp_model
    model=cp_model.CpModel()
    a=model.new_int_var(0,8,'a')
    b=model.new_int_var(0,8,'b')
    model.add(2*a+b<=8)
    model.add(a+2*b<=8)
    model.maximize(40*a+30*b)
    solver=cp_model.CpSolver()
    result=solver.solve(model)
    if result not in (cp_model.OPTIMAL,cp_model.FEASIBLE): raise RuntimeError('No feasible solution')
    return int(solver.objective_value),solver.value(a),solver.value(b)
if __name__=='__main__':
    expected=exhaustive()
    print('Reference exhaustive result',expected)
    try:
        result=solve_ortools()
        assert result[0]==expected[0]
        print('OR-Tools result',result)
    except ImportError:
        print('OR-Tools missing. Install: python -m pip install ortools')
