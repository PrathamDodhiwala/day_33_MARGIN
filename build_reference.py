import csv, pathlib, math, itertools, json, zipfile
from collections import defaultdict
from scipy.optimize import milp, Bounds, LinearConstraint
import numpy as np
from artifact_tool import Workbook, SpreadsheetFile
from docx import Document
from docx.shared import Inches, Pt, RGBColor
P=pathlib.Path(__file__).resolve().parent
def write(name, rows):
 with (P/name).open('w',newline='') as f: w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def read(p): return list(csv.DictReader(open(p)))
hist=[r for r in read(P/'source_cashflow.csv' if (P/'source_cashflow.csv').exists() else '/mnt/data/Day_32_CASHFLOW/data/historical_cashflow.csv') if '2025-04'<=r['month']<='2026-03']
ledger=read(P/'source_ledger.csv' if (P/'source_ledger.csv').exists() else '/mnt/data/Day_31_LEDGER/data/sample_data.csv')[-1]
products=['Precision valves','Industrial pumps','Control panels','Bearing assemblies','Filter modules']; segments=['OEM','Distributor','Direct enterprise']; shares=[.28,.24,.20,.16,.12]; units=[280,180,130,400,350]; discounts=[.04,.09,.02]; mix=[.45,.35,.20]; weights=[.85,.95,1.05,1.10,1.30]; resources=[(2,3,4),(4,2,5),(3,5,3),(1,1,2),(2,1,3)]
master=[]
for i,p in enumerate(products): master.append(dict(product_id=f'P{i+1}',product_category=p,monthly_capacity_units=math.ceil(units[i]*1.35),labour_hours_per_unit=resources[i][0],machine_hours_per_unit=resources[i][1],material_kg_per_unit=resources[i][2],min_demand=20,max_demand=100))
rows=[]; alloc=[]; centres=[]
for h in hist:
 m=h['month']; rev=float(h['revenue']); cogs=float(h['cogs']); op=float(h['wages'])+float(h['opex']); dep=80/12
 # allocations to product-segment lines: variable production weighted by revenue and relative cost; fixed factory by production machine hours; selling by segment service weight; fixed admin/marketing/depreciation by revenue
 temp=[]
 for i in range(5):
  for j in range(3):
   q=max(1,round(units[i]*mix[j]*rev/200)); net=rev*shares[i]*mix[j]; temp.append((i,j,q,net))
 vw=sum(n*weights[i] for i,j,q,n in temp); mh=sum(q*resources[i][1] for i,j,q,n in temp); sw=sum(n*[.85,1.2,1.0][j] for i,j,q,n in temp)
 pools={'factory_fixed':cogs*.20,'admin':op*.45,'marketing':op*.15,'other_fixed':op*.10,'depreciation':dep}
 for k,v in pools.items():centres.append(dict(month=m,cost_centre=k,pool_lakh=v,driver='machine_hours' if k=='factory_fixed' else 'net_revenue'))
 for i,j,q,n in temp:
  v=cogs*.80*n*weights[i]/vw; f=pools['factory_fixed']*q*resources[i][1]/mh; selling=op*.30*n*[.85,1.2,1.0][j]/sw
  a={k:val*n/rev for k,val in pools.items() if k!='factory_fixed'}; a['factory_fixed']=f
  for k,val in a.items():alloc.append(dict(month=m,product_id=f'P{i+1}',customer_segment=segments[j],cost_centre=k,allocated_lakh=val,driver_value=q*resources[i][1] if k=='factory_fixed' else n,driver_total=mh if k=='factory_fixed' else rev))
  cap=master[i]['monthly_capacity_units']; price=n*1e5/q/(1-discounts[j]);
  rows.append(dict(month=m,product_id=f'P{i+1}',product_category=products[i],customer_segment=segments[j],units_produced=q,units_sold=q,selling_price_inr=price,discount_rate=discounts[j],net_revenue_lakh=n,direct_material_lakh=v*.55,direct_labour_lakh=v*.30,variable_mfg_overhead_lakh=v*.15,fixed_mfg_overhead_lakh=f,packaging_lakh=selling*.3,distribution_lakh=selling*.4,commission_lakh=selling*.3,admin_lakh=a['admin'],marketing_lakh=a['marketing'],other_opex_lakh=a['other_fixed'],depreciation_lakh=dep*n/rev,capacity_allocated_units=cap*mix[j],capacity_utilisation=q/(cap*mix[j])))
write('product_sales.csv',rows);write('product_master.csv',master);write('cost_centres.csv',centres);write('cost_allocation.csv',alloc)
varcols=['direct_material_lakh','direct_labour_lakh','variable_mfg_overhead_lakh','packaging_lakh','distribution_lakh','commission_lakh']; fixedcols=['fixed_mfg_overhead_lakh','admin_lakh','marketing_lakh','other_opex_lakh','depreciation_lakh']
def stats(rr):
 s=lambda k:sum(r[k] for r in rr); R=s('net_revenue_lakh'); V=sum(s(k) for k in varcols); F=sum(s(k) for k in fixedcols); Q=s('units_sold'); C=R-V; G=R-s('direct_material_lakh')-s('direct_labour_lakh')-s('variable_mfg_overhead_lakh')-s('fixed_mfg_overhead_lakh'); return dict(revenue_lakh=R,units=Q,variable_lakh=V,fixed_lakh=F,contribution_lakh=C,ebit_lakh=C-F,gross_profit_lakh=G,cm_ratio=C/R,ebit_margin=(C-F)/R,contribution_per_unit_inr=C*1e5/Q)
base=stats(rows); assert abs(base['ebit_lakh']-210)<1e-8 and abs(base['gross_profit_lakh']-770)<1e-8
expected=[dict(scope='Company',key='FY2026',**base)] + [dict(scope='Product',key=f'P{i+1}',**stats([r for r in rows if r['product_id']==f'P{i+1}'])) for i in range(5)]+[dict(scope='Customer',key=s,**stats([r for r in rows if r['customer_segment']==s])) for s in segments];write('expected_profitability.csv',expected)
scens=[('Base',0,0,0,0,0,0,0,0),('Price +5%',.05,0,0,0,0,0,0,0),('Price -5%',-.05,0,0,0,0,0,0,0),('Materials +10%',0,0,.1,0,0,0,0,0),('Labour +10%',0,0,0,.1,0,0,0,0),('Volume -10%',0,-.1,0,0,0,0,0,0),('Fixed +10%',0,0,0,0,.1,0,0,0),('Mix shift',0,0,0,0,0,.1,-.1,0),('Capacity expansion',0,.1,0,0,.05,0,0,0),('Discount campaign',0,.08,0,0,0,0,0,.05)]
keys=['scenario','price_change','volume_change','material_change','labour_change','fixed_change','p1_volume_change','p5_volume_change','extra_discount']; ss=[dict(zip(keys,s)) for s in scens];write('scenario_assumptions.csv',ss)
for s in ss:
 R=V=0
 for r in rows:
  q=(1+s['volume_change'])*(1+(s['p1_volume_change'] if r['product_id']=='P1' else s['p5_volume_change'] if r['product_id']=='P5' else 0));R+=r['net_revenue_lakh']*q*(1+s['price_change'])*(1-s['extra_discount']); V+=q*(sum(r[k] for k in varcols)+r['direct_material_lakh']*s['material_change']+r['direct_labour_lakh']*s['labour_change'])
 s['revenue_lakh']=R;s['variable_lakh']=V;s['fixed_lakh']=base['fixed_lakh']*(1+s['fixed_change']);s['ebit_lakh']=R-V-s['fixed_lakh']
write('expected_scenarios.csv',ss)
# integer optimization example uses actual annual weighted contribution per unit; separate pilot capacity
cs=np.array([e['contribution_per_unit_inr'] for e in expected[1:6]]); A=np.array(resources).T; limits=np.array([650,650,900]); opt=milp(-cs,integrality=np.ones(5),bounds=Bounds([20]*5,[100]*5),constraints=LinearConstraint(A,-np.inf,limits)); assert opt.success; x=np.rint(opt.x).astype(int); optval=float(cs@x); assert np.all(A@x<=limits)
optrows=[dict(product_id=f'P{i+1}',contribution_inr=float(cs[i]),labour=resources[i][0],machine=resources[i][1],material=resources[i][2],min_units=20,max_units=100,optimal_units=int(x[i])) for i in range(5)];write('optimisation_example.csv',optrows)
print('BASE',base,'OPT',x,optval,A@x,'SCEN',[(s['scenario'],round(s['ebit_lakh'],2)) for s in ss],flush=True)
# workbook construction
from string import ascii_uppercase
def col(n):
 s='';n+=1
 while n:n,r=divmod(n-1,26);s=chr(65+r)+s
 return s
def put(w,name,data):
 sh=w.worksheets.add(name);n=len(data);m=len(data[0]);sh.get_range_by_indexes(0,0,n,m).values=data;sh.get_range_by_indexes(0,0,1,m).format={'fill':'#743D32','font':{'bold':True,'color':'#FFFFFF'},'row_height':32,'wrap_text':True};sh.get_range_by_indexes(0,0,n,m).format.column_width=21;sh.freeze_panes.freeze_rows(1)
 if n>1:sh.get_range_by_indexes(1,0,n-1,m).set_number_format('#,##0.00;[Red](#,##0.00);"-"')
 return sh
def table(w,name,rr):return put(w,name,[list(rr[0])]+[list(r.values()) for r in rr])
def fm(sh,r,c,mat):sh.get_range_by_indexes(r,c,len(mat),len(mat[0])).formulas=mat
w=Workbook.create();s=put(w,'Instructions',[['MARGIN / FY2026','Guidance'],['Units','INR lakh except per unit INR; 1 lakh = 100000 INR'],['Inputs','Blue text = editable inputs. Historical assumptions are synthetic.'],['Continuity','Day 31 annual and Day 32 monthly revenue, COGS, cash opex.'],['Inventory','Production equals sales; inventory change attributed to raw materials.'],['Scenarios','Static assumptions, not forecasts of demand; check capacity before execution.'],['Source','Day 31 sample_data.csv; Day 32 historical_cashflow.csv']]);s.get_range('B:B').format.column_width=95
h=table(w,'Historical Financial Data',rows);N=len(rows)+1;h.get_range('E2:V181').format.font.color='#0000FF';h.get_range('W1:AD1').values=[['Gross revenue L','Variable L','Fixed L','COGS L','Gross profit L','Contribution L','EBIT L','CM/unit INR']];h.get_range('W1:AD1').format={'fill':'#743D32','font':{'bold':True,'color':'#FFFFFF'},'wrap_text':True};h.get_range('W:AD').format.column_width=20
fm(h,1,8,[[f'=F{r}*G{r}*(1-H{r})/100000'] for r in range(2,N+1)]);fm(h,1,22,[[f'=F{r}*G{r}/100000',f'=SUM(J{r}:L{r},N{r}:P{r})',f'=SUM(M{r},Q{r}:T{r})',f'=SUM(J{r}:M{r})',f'=I{r}-Z{r}',f'=I{r}-X{r}',f'=AB{r}-Y{r}',f'=IF(F{r}>0,AB{r}*100000/F{r},"N/M")'] for r in range(2,N+1)]);h.get_range('H2:H181').set_number_format('0.0%');h.get_range('V2:V181').set_number_format('0.0%');h.get_range('W2:AD181').set_number_format('#,##0.00;[Red](#,##0.00);"-"')
table(w,'Product Master',master);table(w,'Cost Classification',[dict(field=k,behaviour='Variable' if k in varcols else 'Fixed',driver='Production units' if k in varcols[:3] else 'Sold units/service' if k in varcols else 'Period pool',statement='COGS' if k in varcols[:3]+['fixed_mfg_overhead_lakh'] else 'Opex') for k in varcols+fixedcols]);a=table(w,'Cost Allocation',alloc);M=len(alloc)+1;a.get_range('I1:L61').values=[list(centres[0])]+[list(z.values()) for z in centres];a.get_range('I1:L1').format={'fill':'#743D32','font':{'bold':True,'color':'#FFFFFF'}};a.get_range('I:L').format.column_width=22;fm(a,1,4,[[f'=F{r}/G{r}*SUMIFS($K$2:$K$61,$I$2:$I$61,A{r},$J$2:$J$61,D{r})'] for r in range(2,M+1)])
# Link each historical fixed-cost field to its matching allocation row.
for c,offset in [(12,4),(16,0),(17,1),(18,2),(19,3)]:
 fm(h,1,c,[[f"='Cost Allocation'!E{2+5*i+offset}"] for i in range(len(rows))])
 h.get_range_by_indexes(1,c,len(rows),1).format.font.color='#008000'
H="'Historical Financial Data'!";rg=lambda c:f'{H}${c}$2:${c}${N}'
for name,g,ids in [('Product Profitability','B',[f'P{i+1}' for i in range(5)]),('Customer Profitability','D',segments)]:
 s=put(w,name,[['Key','Revenue L','Units','Variable L','Fixed L','Contribution L','EBIT L','Gross profit L','CM ratio','EBIT margin','CM/unit INR']]+[[i]+[None]*10 for i in ids]);fm(s,1,1,[['='+f'SUMIF({rg(g)},A{r},{rg(c)})' for c in ['I','F','X','Y','AB','AC','AA']]+[f'=IF(B{r}>0,F{r}/B{r},"N/M")',f'=IF(B{r}>0,G{r}/B{r},"N/M")',f'=IF(C{r}>0,F{r}*100000/C{r},"N/M")'] for r in range(2,len(ids)+2)]);s.get_range(f'I2:J{len(ids)+1}').set_number_format('0.00%')
s=put(w,'Contribution Analysis',[['Metric','Value','Unit']]+[[k,None,u] for k,u in [('Revenue','lakh'),('Variable','lakh'),('Fixed','lakh'),('Contribution','lakh'),('EBIT','lakh'),('Units','units'),('Gross profit','lakh'),('CM ratio','%'),('EBIT margin','%'),('CM per unit','INR'),('Gross margin','%'),('Gross revenue','lakh')]]);fm(s,1,1,[[f'=SUM({rg(c)})'] for c in ['I','X','Y','AB','AC','F','AA']]+[['=IF(B2>0,B5/B2,"N/M")'],['=IF(B2>0,B6/B2,"N/M")'],['=IF(B7>0,B5*100000/B7,"N/M")'],['=IF(B2>0,B8/B2,"N/M")'],[f'=SUM({rg("W")})']]);s.get_range('B9:B10').set_number_format('0.00%');s.get_range('B12').set_number_format('0.00%')
C="'Contribution Analysis'!";s=put(w,'Break-even Analysis',[['Metric','Value'],['Target EBIT L',100],['Break-even units',None],['Break-even revenue L',None],['MOS L',None],['MOS %',None],['Operating leverage',None],['Target units',None]]);fm(s,2,1,[[f'=IF({C}B11>0,{C}B4*100000/{C}B11,"N/M")'],[f'=IF({C}B9>0,{C}B4/{C}B9,"N/M")'],[f'=IF(ISNUMBER(B4),{C}B2-B4,"N/M")'],[f'=IF(AND(ISNUMBER(B5),{C}B2>0),B5/{C}B2,"N/M")'],[f'=IF({C}B6>0,{C}B5/{C}B6,"N/M")'],[f'=IF({C}B11>0,({C}B4+B2)*100000/{C}B11,"N/M")']]);s.get_range('B6').set_number_format('0.00%')
s=put(w,'Pricing Simulator',[['Driver','Value'],['Price change',.05],['Volume change',0],['Variable unit cost change',0],['Additional discount',0],['Revenue L',None],['Variable cost L',None],['EBIT L',None]]);fm(s,5,1,[[f'={C}B2*(1+B2)*(1+B3)*(1-B5)'],[f'={C}B3*(1+B3)*(1+B4)'],[f'=B6-B7-{C}B4']]);s.get_range('B2:B5').set_number_format('0.0%');s.get_range('B2:B5').format.font.color='#0000FF';s.get_range('D1:I7').values=[['Price / volume',-.2,-.1,0,.1,.2]]+[[v]+[None]*5 for v in [-.1,-.05,0,.05,.1,.15]];fm(s,1,4,[[f'={C}$B$2*(1+$D{r})*(1+{col(j)}$1)*(1-$B$5)-{C}$B$3*(1+{col(j)}$1)*(1+$B$4)-{C}$B$4' for j in range(4,9)] for r in range(2,8)]);s.get_range('E2:I7').conditional_formats.add_color_scale({'minColor':'#FECACA','midColor':'#FFFFFF','maxColor':'#A7F3D0'})
s=table(w,'Product Mix Analysis',optrows);s.get_range('I1:M6').values=[['Contribution INR','Labour used','Machine used','Material used','CM/machine hour']]+[[None]*5 for _ in range(5)];fm(s,1,8,[[f'=B{r}*H{r}',f'=C{r}*H{r}',f'=D{r}*H{r}',f'=E{r}*H{r}',f'=B{r}/D{r}'] for r in range(2,7)]);s.get_range('H8:L9').values=[['Total',None,None,None,None],['Limit',None,650,650,900]];fm(s,7,8,[[f'=SUM({c}2:{c}6)' for c in 'IJKL']])
s=put(w,'Scenario Analysis',[keys+['Revenue L','Variable L','Fixed L','EBIT L']]+[list(z[:9])+[None]*4 for z in scens]);s.get_range('B2:I11').set_number_format('0.0%');s.get_range('B2:I11').format.font.color='#0000FF'
for r in range(2,12):
 def adj(c):return f'(SUM({rg(c)})+G{r}*SUMIF({rg("B")},"P1",{rg(c)})+H{r}*SUMIF({rg("B")},"P5",{rg(c)}))'
 fm(s,r-1,9,[[f'={adj("I")}*(1+C{r})*(1+B{r})*(1-I{r})',f'=({adj("X")}+D{r}*{adj("J")}+E{r}*{adj("K")})*(1+C{r})',f'={C}B4*(1+F{r})',f'=J{r}-K{r}-L{r}']])
s=put(w,'Variance Analysis',[['Metric','Budget','Actual','Favourable variance'],['Units',base['units']/.95,base['units'],None],['Net price INR',base['revenue_lakh']*1e5/base['units']/.98,base['revenue_lakh']*1e5/base['units'],None],['Variable cost/unit INR',base['variable_lakh']*1e5/base['units']/.97,base['variable_lakh']*1e5/base['units'],None],['Fixed cost L',base['fixed_lakh']*.98,base['fixed_lakh'],None]]+[[k,None,None,None] for k in ['Budget EBIT L','Price variance L','Volume variance L','Variable cost variance L','Fixed variance L','Actual EBIT L','Bridge check']]);fm(s,5,3,[['=B2*(B3-B4)/100000-B5'],['=(C3-B3)*C2/100000'],['=(C2-B2)*(B3-B4)/100000'],['=(B4-C4)*C2/100000'],['=B5-C5'],['=C2*(C3-C4)/100000-C5'],['=SUM(D6:D10)-D11']])
s=put(w,'Management Dashboard',[['MARGIN | FY2026','Value'],['Revenue L',None],['Gross profit L',None],['Contribution L',None],['EBIT L',None],['EBIT margin',None],['Break-even revenue L',None],['Margin of safety %',None]]);fm(s,1,1,[[f'={C}B2'],[f'={C}B8'],[f'={C}B5'],[f'={C}B6'],[f'={C}B10'],["='Break-even Analysis'!B4"],["='Break-even Analysis'!B6"]]);s.get_range('B6').set_number_format('0.0%');s.get_range('B8').set_number_format('0.0%');s.get_range('D1:F6').values=[['Product','Contribution L','EBIT L']]+[[p,None,None] for p in products];fm(s,1,4,[[f"='Product Profitability'!F{r}",f"='Product Profitability'!G{r}"] for r in range(2,7)]);s.get_range('D:D').format.column_width=28;s.get_range('E:F').format.column_width=20;s.get_range('D1:F1').format={'fill':'#743D32','font':{'bold':True,'color':'#FFFFFF'},'row_height':32,'wrap_text':True};s.get_range('E2:F6').set_number_format('#,##0.00;[Red](#,##0.00);"-"')
try:ch=s.charts.add('bar',s.get_range('D1:F6'));ch.title_text='Product contribution and allocated EBIT';ch.set_position('D8','K24')
except Exception as e:print(e)
s=put(w,'Validation Checks',[['Check','Expected','Actual','Difference']]+[[k,v,None,None] for k,v in [('Revenue',2400),('COGS',1630),('Cash opex',480),('Depreciation',80),('EBIT',210),('Fixed allocations',742),('Inventory unit movement',0)]]);fm(s,1,2,[[f'={C}B2'],[f'=SUM({rg("Z")})'],[f'=SUM({rg("N")},{rg("O")},{rg("P")},{rg("Q")},{rg("R")},{rg("S")})'],[f'=SUM({rg("T")})'],[f'={C}B6'],[f"=SUM('Cost Allocation'!E2:E{M})"],[f'=SUM({rg("E")})-SUM({rg("F")})']]);fm(s,1,3,[[f'=C{r}-B{r}'] for r in range(2,9)])
refs=[dict(source='ICAI Cost and Management Accounting',url='https://www.icai.org/post/17989',use='Marginal costing, overhead, ABC, standard costing'),dict(source='ICAI earlier cost material',url='https://www.icai.org/post/12431',use='Standard and marginal costing'),dict(source='IAS 2 inventory',url='https://standards.xrb.govt.nz/standards-navigator/nz-ias-2/',use='Normal capacity, fixed overhead'),dict(source='ACCA PM report',url='https://www.accaglobal.com/content/dam/acca/global/PDF-students/acca/f5/examinersreports/pm-examreport-m19.pdf',use='Contribution per limiting factor')];table(w,'References',refs)
print(w.inspect({'kind':'table','range':'Validation Checks!A1:D8','include':'values,formulas','table_max_rows':8,'table_max_cols':4}).ndjson,flush=True)
SpreadsheetFile.export_xlsx(w).save(str(P/'financial_model.xlsx'))
try:w.render({'sheet_name':'Management Dashboard','range':'A1:K24','scale':1}).save(str(P/'margin_preview.png'))
except Exception as e:print('render',e)
wd=Workbook.create();table(wd,'Sales',rows);table(wd,'Products',master);table(wd,'Cost Centres',centres);table(wd,'Allocations',alloc);SpreadsheetFile.export_xlsx(wd).save(str(P/'financial_dataset.xlsx'))
D=[]
for fn,rr in [('product_sales',rows),('product_master',master),('cost_centres',centres),('cost_allocation',alloc),('scenario_assumptions',[dict(zip(keys,z)) for z in scens]),('expected_profitability',expected),('optimisation_example',optrows)]:
 for k,v in rr[0].items():D.append(dict(dataset=fn,field=k,type='string' if isinstance(v,str) else 'integer' if isinstance(v,int) else 'number',unit='INR lakh' if 'lakh' in k else 'INR' if 'inr' in k else 'fraction' if any(t in k for t in ['rate','change','ratio','margin','utilisation','discount']) else 'hours' if 'hours' in k else 'kg' if 'kg' in k else 'units/count or label',definition=k.replace('_',' '),required='Yes'))
wd=Workbook.create();table(wd,'Data Dictionary',D);SpreadsheetFile.export_xlsx(wd).save(str(P/'data_dictionary.xlsx'))
R,V,F,Cm,Q=base['revenue_lakh'],base['variable_lakh'],base['fixed_lakh'],base['contribution_lakh'],base['units'];be=F/(Cm/R);target=(F+100)*Q/Cm
cases=[('Normal EBIT','R-V-F',210),('Operating loss','100-80-30',-10),('Zero sales','0-0-30',-30),('Zero sales ratio','0/0','N/M'),('Zero fixed','F=0 C>0 BE revenue',0),('Negative contribution','R100 V110 F20 BE','N/M'),('Zero contribution','R100 V100 F20 BE','N/M')]+[(z['scenario'],'Scenario EBIT',z['ebit_lakh']) for z in ss[1:]]+[('Break-even revenue','F/CM ratio',be),('Break-even units','F*Q/CM',F*Q/Cm),('Target EBIT 100','(F+100)*Q/CM',target),('Margin of safety','R-BE',R-be),('MOS ratio','(R-BE)/R',(R-be)/R),('Operating leverage','CM/EBIT',Cm/210),('Weighted mix','Sum unit shares',1),('Allocation','Pools less allocations',0),('Capacity','Reject above capacity','Reject'),('Optimisation','Maximum integer contribution INR',optval),('Optimisation feasibility','Resource and demand bounds','Feasible'),('Missing input','Missing unit price','Reject'),('Revenue reconciliation','Revenue less 2400',0),('COGS reconciliation','COGS less 1630',0),('Cash opex reconciliation','Cash opex less 480',0),('Inventory example','100 produced 80 sold fixed OH1000; absorption less marginal',200),('Negative EBIT leverage','Contribution / negative EBIT','N/M')];tr=[dict(test_id=f'M{i+1:02}',description=a,calculation=b,expected=c,tolerance='1e-6 numeric; optimisation INR 0.01; exact text',actual_application='',status='Pending') for i,(a,b,c) in enumerate(cases)];wd=Workbook.create();table(wd,'Application Tests',tr);SpreadsheetFile.export_xlsx(wd).save(str(P/'financial_validation.xlsx'));write('validation_cases.csv',tr)
recon=[]
for h0 in hist:
 rr=[r for r in rows if r['month']==h0['month']];t=stats(rr);recon.append(dict(month=h0['month'],revenue_difference=t['revenue_lakh']-float(h0['revenue']),cogs_difference=t['revenue_lakh']-t['gross_profit_lakh']-float(h0['cogs']),cash_opex_difference=sum(sum(r[k] for k in varcols[3:]+fixedcols[1:4]) for r in rr)-float(h0['wages'])-float(h0['opex'])))
assert all(abs(v)<1e-8 for z in recon for k,v in z.items() if k!='month');write('historical_reconciliation.csv',recon)
(P/'summary.json').write_text(json.dumps(dict(base=base,products=expected[1:6],customers=expected[6:],scenarios=ss,opt_units=x.tolist(),opt_value=optval,resources_used=(A@x).tolist(),break_even_revenue=be,break_even_units=F*Q/Cm,target_units=target),indent=2))
