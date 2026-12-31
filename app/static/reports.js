// A self-contained print document: all charts are inline SVG, with no app dependency.
const ReportDocument=(()=>{
 const escape=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function active(key,p){
  if(['pkv_now','pkv_ret','pkv_basic'].includes(key))return p.health=='pkv';
  if(['gross_later','step_after'].includes(key))return p.salary_mode=='step';
  if(['raise_percent','raise_every'].includes(key))return p.salary_mode=='recurring';
  if(['gig_type','gig_until'].includes(key))return p.gig>0;
  if(key=='company_taxable')return p.company_pension>0;
  if(['plan_end','draw','lump','etf_rule'].includes(key))return p.mode!='break';
  if(key=='annuity_per_10k')return p.mode=='annuity';
  if(key=='refund_target')return p.invest_refund;
  if(key=='child_count')return p.has_children;
  return true;
 }
 function settings(p,groups,t,num){
  return groups.map(([title,,fields])=>{
   const rows=fields.filter(([key])=>active(key,p)).map(([key,label,type,options,,,scale=1])=>{
    if(p.mode=='annuity')label=({plan_end:'ETF payout plan ends at age',draw:'ETF payout speed (%)'}[key]||label);
    let value;
    if(type=='c')value=t(p[key]?'Yes':'No');
    else if(type=='s')value=t(options.find(([v])=>v==p[key])?.[1]??String(p[key]));
    else value=key=='start_year'?String(p[key]):num(+(p[key]*scale).toFixed(4),Number.isInteger(p[key]*scale)?0:2);
    return `<dt>${escape(t(label))}</dt><dd>${escape(value)}</dd>`;
   }).join('');
   const children=title=='Children'&&p.has_children?p.children.map((child,i)=>
    `<p>${escape(t('Child {n}',{n:i+1}))}: ${escape(t('Age at start'))} ${child.age}; ${escape(t('Kindergeld expected until age'))} ${child.eligible_until}; ${escape(t('AV child subsidy goes to me'))}: ${escape(t(child.subsidy_to_you?'Yes':'No'))}; ${escape(t('My share of child tax allowances'))}: ${num(child.tax_share*100)} %.</p>`).join(''):'';
   return `<div class="setting-group"><h3>${escape(t(title))}</h3><dl>${rows}</dl>${children}</div>`;
  }).join('');
 }
 function create({language,translate:t,formatNumber:num,params,groups,calculatedAt,version,content,styles}){
  const title=t('AV-Depot vs. ETF — Report'),date=calculatedAt.toLocaleString(language=='de'?'de-DE':'en-GB');
  return `<!doctype html><html lang="${escape(language)}" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>${escape(title)} – ${escape(calculatedAt.toISOString().slice(0,10))}</title><style>${styles}
:root{font-size:100%;color-scheme:light;--page:#fff;--card:#fff;--ink:#171717;--ink2:#444;--mute:#666;--line:#d6dce4;--av:#2a78d6;--etf:#eb6834;--neg:#bd3546;--mid:#edf2f8;--sensitivity-positive:var(--av);--sensitivity-negative:var(--neg)}
body{background:white;color:var(--ink);font-size:14px;line-height:1.45}.report{max-width:1100px;margin:auto;padding:32px}.report header{border-bottom:3px solid var(--av);padding-bottom:16px;margin-bottom:24px}.report header h1{font-size:26px;margin:0 0 10px}.report header p{max-width:none;margin:4px 0}.report .card{border-radius:5px;box-shadow:none;margin-bottom:22px}.report .scroll{overflow:visible}.report .plot{width:100%!important;max-width:100%}.report svg{width:100%;max-width:100%;height:auto;overflow:visible}.report svg text{stroke:none;paint-order:normal}.report .two{display:block}.report .late{opacity:1}.report .tabs,.report .q{display:none}.report table{width:100%;font-size:12px}.report #tbl table{font-size:10px}.report th,.report td{padding:5px}.report .tiles{margin:20px 0}.report p{max-width:none}.report .report-toolbar{display:flex;gap:16px;align-items:center;margin-bottom:24px;padding:16px;background:var(--mid)}.report .report-toolbar p{margin:0}.report .settings-summary{border-top:3px solid var(--av);margin-top:32px;padding-top:20px}.settings-grid{columns:2;column-gap:28px}.setting-group{break-inside:avoid;margin-bottom:16px}.setting-group h3{margin:0 0 6px}.setting-group dl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 12px;margin:0;font-size:12px}.setting-group dt{font-weight:400;color:var(--ink2)}.setting-group dd{margin:0;text-align:right;font-variant-numeric:tabular-nums}.setting-group p{font-size:11px;margin:6px 0}.report footer{margin-top:24px;font-size:11px}
@page{size:A4 portrait;margin:14mm 12mm}
@media print{html,body{font-size:10pt;margin:0;padding:0}.report{padding:0;max-width:none}.report .report-toolbar{display:none}.report header h1{font-size:20pt}.report .card{padding:12px;margin:0 0 16px;break-inside:avoid}.report h2{font-size:13pt}.report h3{font-size:11pt}.report p,.report li{font-size:9pt}.report .verdict{font-size:16pt}.report svg text{font-size:12px}.report table{font-size:8pt}.report #tbl table{font-size:7.5pt}.report th,.report td{padding:4px 3px}.report .heat td{min-width:0}.report .tiles{grid-template-columns:repeat(2,1fr);gap:12px}.report .tiles b{font-size:15pt}.report .tiles span{font-size:8pt}.report .settings-summary{break-before:page}.report .setting-group dl{font-size:8pt}.report .setting-group p{font-size:8pt}a{color:inherit;text-decoration:none}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@media screen and (max-width:650px){.report{padding:16px}.settings-grid{columns:1}.report .report-toolbar{display:block}.report .report-toolbar p{margin-top:8px}.report .scroll{overflow-x:auto}}
</style></head><body><main class="report"><div class="report-toolbar"><button type="button" onclick="window.print()">${escape(t('Print / Save as PDF'))}</button><p>${escape(t('Choose “Save as PDF” as the destination in the print dialog.'))}</p></div>
<header><h1>${escape(title)}</h1><p>${escape(t('Calculation from {date} · Calculator version {version}',{date,version}))}</p><p>${escape(t(params.nominal?'Plain euros (nominal)':"Today's purchasing power"))}</p><p>${escape(t('This report contains the last completed calculation and the settings used for it.'))}</p></header>
${content}
<section class="settings-summary"><h2>${escape(t('Settings summary'))}</h2><div class="settings-grid">${settings(params,groups,t,num)}</div></section>
<footer>${escape(t('Model calculation based on historical assumptions. Not financial, investment, or tax advice. Simulation frequencies describe this model, not guaranteed probabilities for your future.'))}</footer>
</main><script>window.addEventListener('load',()=>{requestAnimationFrame(()=>{window.focus();window.print()})},{once:true});<\/script></body></html>`;
 }
 return{create,settings};
})();
