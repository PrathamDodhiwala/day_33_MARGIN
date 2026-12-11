from pathlib import Path
import pandas as pd
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
P=Path(__file__).resolve().parents[1]/'financial_reference'/'Day_33_MARGIN'
def read(n): return pd.read_csv(P/(n+'.csv'))
d=read('product_sales'); master=read('product_master'); assumptions=read('scenario_assumptions')
v=['direct_material_lakh','direct_labour_lakh','variable_mfg_overhead_lakh','packaging_lakh','distribution_lakh','commission_lakh']; f=['fixed_mfg_overhead_lakh','admin_lakh','marketing_lakh','other_opex_lakh','depreciation_lakh']
def stats(x):
 r=x.net_revenue_lakh.sum(); V=x[v].sum().sum(); F=x[f].sum().sum(); q=x.units_sold.sum(); c=r-V; e=c-F
 return dict(revenue_lakh=float(r),units=int(q),variable_lakh=float(V),fixed_lakh=float(F),contribution_lakh=float(c),ebit_lakh=float(e),gross_profit_lakh=float(r-x[v[:3]+f[:1]].sum().sum()),cm_ratio=float(c/r) if r else None,ebit_margin=float(e/r) if r else None,contribution_per_unit_inr=float(c*1e5/q) if q else None)
def scenario(s):
 q=(1+s['volume_change'])*(1+np.where(d.product_id=='P1',s['p1_volume_change'],np.where(d.product_id=='P5',s['p5_volume_change'],0))); r=(d.net_revenue_lakh*q*(1+s['price_change'])*(1-s['extra_discount'])).sum(); V=(q*(d[v].sum(axis=1)+d.direct_material_lakh*s['material_change']+d.direct_labour_lakh*s['labour_change'])).sum(); F=d[f].sum().sum()*(1+s['fixed_change']); return dict(revenue_lakh=float(r),variable_lakh=float(V),fixed_lakh=float(F),ebit_lakh=float(r-V-F))
def optimize(limits=[650,650,900]):
 c=np.array([stats(d[d.product_id==p])['contribution_per_unit_inr'] for p in master.product_id]); A=master[['labour_hours_per_unit','machine_hours_per_unit','material_kg_per_unit']].to_numpy().T; o=milp(-c,integrality=np.ones(len(c)),bounds=Bounds(master.min_demand,master.max_demand),constraints=LinearConstraint(A,-np.inf,limits));
 if not o.success: return {'feasible':False}
 x=np.rint(o.x).astype(int); return dict(feasible=True,units=x.tolist(),contribution_inr=float(c@x),used=(A@x).tolist(),limits=limits)
def validation():
 results=[]
 for _,r in read('expected_profitability').iterrows():
  x=d if r.scope=='Company' else d[d['product_id' if r.scope=='Product' else 'customer_segment']==r.key]; a=stats(x)
  for k,val in a.items(): results.append(dict(test=f'{r.scope} {r.key} {k}',passed=bool(abs(val-r[k])<1e-6)))
 for _,r in read('expected_scenarios').iterrows():
  for k,val in scenario(r).items(): results.append(dict(test=f'{r.scenario} {k}',passed=bool(abs(val-r[k])<1e-6)))
 for i,r in read('optimisation_example').iterrows(): results.append(dict(test=f'Optimal {r.product_id}',passed=optimize()['units'][i]==r.optimal_units))
 return results
app=FastAPI();app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:3000','http://127.0.0.1:3000'],allow_methods=['*'],allow_headers=['*'])
@app.get('/overview')
def overview():
 b=stats(d); return dict(base=b,products=[dict(name=n,**stats(x)) for n,x in d.groupby('product_category')],customers=[dict(name=n,**stats(x)) for n,x in d.groupby('customer_segment')],months=[dict(name=n,**stats(x)) for n,x in d.groupby('month')],costs=[dict(name=k.replace('_lakh','').replace('_',' '),value=float(d[k].sum())) for k in v+f],scenarios=[dict(name=r.scenario,**scenario(r)) for _,r in assumptions.iterrows()],break_even=b['fixed_lakh']/b['cm_ratio'],safety=b['revenue_lakh']-b['fixed_lakh']/b['cm_ratio'],dol=b['contribution_lakh']/b['ebit_lakh'],optimization=optimize(),validation=validation(),product_names=master.product_category.tolist())
@app.get('/scenario')
def simulate(price:float=0,volume:float=0,material:float=0,labour:float=0,fixed:float=0,discount:float=0):
 if not all(np.isfinite(x) and -1<x<=2 for x in [price,volume,material,labour,fixed]) or not 0<=discount<=1: raise HTTPException(422,'Invalid assumption')
 return scenario(dict(price_change=price,volume_change=volume,material_change=material,labour_change=labour,fixed_change=fixed,extra_discount=discount,p1_volume_change=0,p5_volume_change=0))
@app.get('/optimize')
def opt(labour:int=650,machine:int=650,material:int=900):
 if min(labour,machine,material)<0: raise HTTPException(422,'Negative capacity')
 return optimize([labour,machine,material])
