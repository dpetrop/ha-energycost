// EnergyCost 1.5.0-rc.1 · self-contained Lovelace cards
const names = {
  summary: ["Monthly energy", "Ενέργεια μήνα"],
  bill: ["Bill breakdown", "Ανάλυση λογαριασμού"],
  usage: ["Consumption", "Κατανάλωση"],
  solar: ["Solar balance", "Φωτοβολταϊκά"],
  price: ["Supply price", "Τιμή προμήθειας"],
  efficiency: ["EV & heating", "Όχημα και θέρμανση"]
};
const css = `
:host{display:block;--blue:#4196fa;--mint:#14be9c;--orange:#ef9943;--purple:#ae89f6}
ha-card{--mint:color-mix(in srgb,#00b79b 62%,var(--primary-text-color));--blue:color-mix(in srgb,#2084ff 65%,var(--primary-text-color));--orange:color-mix(in srgb,#e8841b 65%,var(--primary-text-color));--purple:color-mix(in srgb,#975aff 65%,var(--primary-text-color));padding:18px;overflow:hidden;font-variant-numeric:tabular-nums;container-type:inline-size}
header,.row,.line,summary{display:flex;align-items:center;gap:10px}
header{margin-bottom:16px;font-weight:600;font-size:17px}
svg{width:30px;height:30px;flex-shrink:0}
label,small,.hint{color:var(--secondary-text-color);font-size:13px;line-height:1.45}
.row,.line,summary{justify-content:space-between}
.row,summary{padding:8px 0}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.grid div{display:flex;flex-direction:column;justify-content:space-between;gap:6px}
b{font-weight:600;overflow-wrap:anywhere}
.grid b{font-size:clamp(16px,5.2cqi,24px);letter-spacing:-.4px}
.hero{font-size:30px;letter-spacing:-.6px}
.line{margin:12px 0 6px}
.track{display:flex;height:8px;border-radius:8px;overflow:hidden;background:var(--divider-color)}
.track i{min-width:0}
details{border-bottom:1px solid var(--divider-color)}
summary,button{cursor:pointer}
summary:before{content:'›';font-size:22px}
details[open] summary:before{transform:rotate(90deg)}
summary span{flex:1}
details .row{padding:6px 0 6px 17px;font-size:13px}
button{color:var(--primary-color);font:inherit;border:0;background:transparent;padding:6px}
header button{margin-left:auto;font-size:14px}
.hint{margin-top:10px}
.history{display:flex;gap:3px;height:54px;align-items:end;margin:12px 0}
.history i{background:var(--blue);flex:1;border-radius:3px 3px 0 0}
@container(max-width:300px){.grid{grid-template-columns:1fr}.grid div{flex-direction:row;align-items:center}.grid b{font-size:16px}}
`;
const logo = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
<path d="M51 15a26 26 0 1 0 3 30" stroke="#2887ff" stroke-width="8"/>
<path d="M12 32h5m-1-11 4 3m4-10 2 5m10-6-1 5" stroke="#2887ff" stroke-width="3" stroke-linecap="round"/>
<path fill="#00cfae" d="M60 12 30 30h8l-9 10 24-15h-7z"/>
<circle cx="30" cy="39" r="5" fill="#2887ff"/>
</svg>`;
const groups = [
  ["supply","Supply","Προμήθεια","orange",[
    ["fixed","Fixed fee","Πάγιο"],["energy","Energy","Ενέργεια"],["reduced","Reduced zone","Μειωμένη ζώνη"],
    ["discount","Discount","Έκπτωση"],["service","Service","Υπηρεσία"],["free_service","Waiver","Απαλλαγή"]]],
  ["regulated","Regulated","Ρυθμιζόμενες","blue",[
    ["transmission","Transmission","ΑΔΜΗΕ"],["network","Distribution","ΔΕΔΔΗΕ"],["capacity","Capacity","Ισχύς"],
    ...[1,2,3].map(i=>["yko"+i,"YKO "+i,"ΥΚΩ "+i]),...[1,2,3].map(i=>["low_yko"+i,"Reduced YKO "+i,"Μειωμένη ΥΚΩ "+i]),["etmear","ETMEAR","ΕΤΜΕΑΡ"]]],
  ["other","Taxes & fees","Φόροι και τέλη","purple",[
    ["excise","Excise","ΕΦΚ"],["fee","Special fee","Ειδικό τέλος"],["municipal","Municipal fees","Δημοτικά τέλη"],
    ["city","City tax","Δημοτικός φόρος"],["tap","Property tax","ΤΑΠ"],["ert","ERT","ΕΡΤ"],["vat","VAT","ΦΠΑ"]]]
];
const esc = s => String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = n => Number.isFinite(n) ? Math.min(100,Math.max(0,n)) : 0;
class EnergyEditor extends HTMLElement {
  setConfig(config){this.config=config;this.render();}
  set hass(h){this.h=h;this.render();}
  render(){
    if(!this.h || !this.config)return;
    if(!this.form){
      this.form=document.createElement("ha-form");
      this.form.schema=["prefix","title","navigation_path"].map(name=>({name,required:name==="prefix",selector:{text:{}}}));
      this.form.computeLabel=({name})=>({prefix:"Supply prefix",title:"Title",navigation_path:"Details path (summary)"})[name];
      this.form.addEventListener("value-changed",e=>{
        this.config={...this.config,...e.detail.value};
        this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this.config},bubbles:true,composed:true}));
      });
      this.append(this.form);
    }
    this.form.hass=this.h;
    this.form.data=this.config;
  }
}
if(!customElements.get("energycost-editor"))customElements.define("energycost-editor",EnergyEditor);
const prefixOf = h => Object.keys(h.states).find(k=>k.startsWith("sensor.") && k.endsWith("_total") &&
  h.states[k].attributes.estimated && h.states[k].attributes.period_start)?.slice(7,-6);
class EnergyCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});}
  static getConfigElement(){return document.createElement("energycost-editor");}
  static getStubConfig(h){return {prefix:prefixOf(h)||"energycost"};}
  setConfig(config){
    if(!/^[a-z0-9_]+$/.test(config.prefix||"")) throw Error("Set prefix, e.g. energycost");
    this.cfg=config;this.previous=null;
    if(this.h) this.hass=this.h;
  }
  getCardSize(){return this.kind==="bill"?6:4;}
  id(key){
    const domain=key==="monthly_budget"?"number":key==="free_energy_now"?"binary_sensor":"sensor";
    return this.cfg.entities?.[key] || domain+"."+this.cfg.prefix+"_"+key;
  }
  set hass(h){
    this.h=h;
    if(!this.cfg)return;
    const c=this.cfg, states=h.states, root=this.shadowRoot;
    const lang=c.language||h.language||"en", el=lang.startsWith("el");
    const tr=(en,gr)=>el?gr:en;
    const entity=k=>states[this.id(k)];
    const val=k=>{
      const s=entity(k)?.state;
      return s!=null && s.trim()!=="" && Number.isFinite(+s)?+s:null;
    };
    const fmt=(n,unit="€",digits=2)=>n==null?"—":n.toLocaleString(el?"el-GR":"en-GB",
      {minimumFractionDigits:unit==="€"?digits:0,maximumFractionDigits:digits})+" "+unit;
    const eur=k=>fmt(val(k)), kwh=k=>fmt(val(k),"kWh");
    const row=(name,value)=>`<div class="row"><span>${esc(name)}</span><b>${esc(value)}</b></div>`;
    const hint=t=>'<div class="hint">'+esc(t)+'</div>';
    const grid=items=>'<div class="grid">'+items.map(([label,value,color])=>
      `<div><label>${esc(label)}</label><b style="color:var(--${color})">${esc(value)}</b></div>`).join("")+'</div>';
    const bar=items=>'<div class="track">'+items.map(([v,color])=>
      `<i style="width:${pct(v)}%;background:var(--${color})"></i>`).join("")+'</div>';
    const total=val("total"), meta=entity("total")?.attributes||{};
    const cycle=!!meta.billing_day || !!meta.custom_start_day;
    const period=meta.period_start?hint(meta.period_start+" – "+meta.period_end):"";
    let body="", action="";
    if(this.kind==="summary" && cycle){
      body=hint(meta.period_start+" – "+meta.expected_end)+grid([
        [tr("Used","Κατανάλωση"),kwh("consumption"),"mint"],
        [tr("Cost to date","Κόστος έως σήμερα"),eur("total"),"blue"],
        [tr("Forecast bill","Πρόβλεψη λογαριασμού"),eur("forecast_bill"),"purple"]]);
      if(val("forecast_bill_energy")!=null)body+=row(tr("Projected consumption","Πρόβλεψη κατανάλωσης"),kwh("forecast_bill_energy"));
    }else if(this.kind==="summary"){
      const predicted=val("forecast_month_cost")!=null;
      body=grid([[tr("Month so far","Μέχρι σήμερα"),kwh("energy_month"),"mint"],
        [tr("Cost to date","Κόστος μήνα"),eur("month_cost"),"blue"],
        [tr("Forecast","Πρόβλεψη"),predicted?eur("forecast_month_cost"):kwh("forecast_month_energy"),"purple"]]);
      if(!predicted)body+=hint(entity("data_quality")?.state==="forecast_needs_profile"?
        tr("Cost forecast needs a time profile.","Η πρόβλεψη κόστους χρειάζεται ωριαίο προφίλ."):
        tr("Insufficient coverage for a cost forecast.","Ελλιπές ιστορικό για πρόβλεψη κόστους."));
    }
    if(this.kind==="summary"){
      const budget=val("monthly_budget"), cost=val("month_cost");
      if(budget!=null){
        body+='<div class="line"><small>'+tr("Monthly budget","Όριο μήνα")+
          '</small><button id="budget">'+(budget?fmt(budget):tr("Set limit","Ορισμός ορίου"))+' ✎</button></div>';
        if(budget && cost!=null){
          const risk=cost>budget || val("forecast_month_cost")>budget;
          body+=bar([[100*cost/budget,risk?"orange":"mint"]])+hint(
            fmt(Math.abs(budget-cost))+" "+(cost>budget?tr("over budget","υπέρβαση"):tr("left","διαθέσιμα"))+
            (risk && cost<=budget?tr(" · projected over budget"," · αναμένεται υπέρβαση"):""));
        }
      }
      if(c.navigation_path)action='<button id="go">'+tr("Details","Ανάλυση")+' ›</button>';
    }
    if(this.kind==="bill"){
      body='<div class="hero">'+eur("total")+'</div>'+period+row(tr("Metered import","Απορρόφηση"),kwh("consumption"));
      const visible=groups.filter(([key])=>val(key)!=null);
      if(total>0)body+=bar(visible.map(([key,,,color])=>[100*val(key)/total,color]));
      for(const [key,en,gr,color,lines] of visible){
        body+=`<details id="${key}"><summary><span>${tr(en,gr)}</span><b style="color:var(--${color})">${eur(key)}</b></summary>`+
          lines.filter(([k])=>val(k)!=null).map(([k,a,b])=>row(tr(a,b),eur(k))).join("")+"</details>";
      }
      if(val("payable")!=null){
        for(const [key,en,el] of [["deposit","Deposit","Εγγύηση"],["refund","Deposit refund (−)","Επιστροφή εγγύησης (−)"],["advance","Advances (−)","Έναντι (−)"],["advance_vat","VAT on advance (−)","ΦΠΑ έναντι (−)"],["balance","Previous balance","Προηγούμενο υπόλοιπο"],["adjustment","Adjustments","Λοιπές κινήσεις"]]){
          if(Number(val(key)))body+=row(tr(en,el),eur(key));
        }
        body+=row(tr("Amount payable","Πληρωτέο"),eur("payable"));
        if(val("payable_difference")!=null)body+=row(tr("Payable − actual","Πληρωτέο − πραγματικό"),eur("payable_difference"));
      }
      if(val("difference")!=null)body+=row(tr("Estimate − actual","Εκτίμηση − πραγματικό"),eur("difference"));
      if(val("forecast_bill")!=null)body+=row(tr("Forecast bill","Πρόβλεψη λογαριασμού")+
        (meta.expected_end?" · "+meta.expected_end:""),eur("forecast_bill"));
      if(meta.scheme==="net_billing")body+=hint(tr("Estimate before export credit","Εκτίμηση πριν την πίστωση εξαγωγής"));
      if(meta.scheme==="net_metering")body+=hint(tr("Supply estimate after energy offset","Εκτίμηση προμήθειας μετά τον ενεργειακό συμψηφισμό"));
    }
    if(this.kind==="solar"){
      body=grid([[tr("Production","Παραγωγή"),kwh("production"),"orange"],[tr("Self-use","Ιδιοκατανάλωση"),kwh("self_consumption"),"mint"],
        [tr("Export","Εξαγωγή"),kwh("grid_export"),"blue"]]);
      for(const [key,en,gr] of [["grid_import","Grid import","Απορρόφηση"],["site_consumption","Site usage","Κατανάλωση εγκατάστασης"],
        ["billable_energy","Billable energy","Χρεώσιμη ενέργεια"],["period_surplus","New surplus","Νέο πλεόνασμα"],
        ["credit_used","Prior credit used","Χρήση προηγούμενης πίστωσης"],["credit_kwh","Remaining credit","Υπόλοιπο πίστωσης"],
        ["battery_charge","Battery charge","Φόρτιση μπαταρίας"],["battery_discharge","Battery discharge","Εκφόρτιση μπαταρίας"],
        ["export_value","Export credit","Πίστωση"],["net_cost","Net cost","Καθαρό κόστος"]]){
        if(val(key)!=null)body+=row(tr(en,gr),["export_value","net_cost"].includes(key)?eur(key):kwh(key));
      }
      if(meta.battery_status==="check_battery")body+=hint(tr("Check battery readings","Έλεγξε τις μετρήσεις μπαταρίας"));
      if(meta.battery_point==="dc")body+=hint(tr("Estimated use before conversion losses","Εκτίμηση πριν από απώλειες μετατροπής"));
      if(meta.profile_days!=null)body+=row(tr("Complete days for forecast","Πλήρεις ημέρες για πρόβλεψη"),meta.profile_days);
      if(val("forecast_bill")!=null)body+=row(tr("Estimated bill","Εκτίμηση λογαριασμού"),eur("forecast_bill"));
      body+=period;
    }
    if(this.kind==="price"){
      const timed=val("current_price")!=null;
      body=grid([[timed?tr("Now","Τώρα"):tr("Base","Βασική"),fmt(val(timed?"current_price":"supply_rate"),"€/kWh",5),"mint"],
        [tr("Next hour","Επόμενη ώρα"),fmt(val("next_hour_price"),"€/kWh",5),"blue"],
        [tr("Free supply","Δωρεάν"),kwh("free_energy"),"purple"]]);
      if(entity("free_energy_now")?.state==="on")body+=hint(tr("Zero supply rate now","Μηδενική χρέωση προμήθειας τώρα"));
      if(!timed && entity("current_price")?.state==="unavailable")body+=hint(tr("Showing the base rate only.","Εμφανίζεται μόνο η βασική τιμή."));
      if(meta.contract_end)body+=row(tr("Contract ends","Λήξη συμβολαίου"),meta.contract_end);
    }
    if(this.kind==="usage"){
      body=grid([[tr("Today","Σήμερα"),kwh("energy_today"),"mint"],[tr("Week","Εβδομάδα"),kwh("energy_week"),"blue"],
        [tr("Year","Έτος"),kwh("energy_year"),"purple"]]);
      const history=entity("history_days")?.attributes;
      const days=history?.daily_kwh||{};
      if(history?.history_status==="check_meter"){
        body+=hint(tr("Check the meter and data quality.","Έλεγξε τον μετρητή και την ποιότητα δεδομένων."));
      }else if(history?.history_status==="waiting_for_boundaries"){
        const dates=[...new Set(Object.values(history.missing_boundaries||{}).flat())].sort();
        if(dates.length)body+=hint(tr("Missing midnight readings","Λείπουν ενδείξεις μεσονυκτίου")+" · "+dates.join(", "));
      }
      const keys=Object.keys(days).sort().slice(-14);
      if(val("energy_month")!=null)body+=row(tr("Month","Μήνας"),kwh("energy_month"));
      if(val("energy_previous_month")!=null)body+=row(tr("Previous month","Προηγούμενος μήνας"),kwh("energy_previous_month"));
      if(keys.length){
        const max=Math.max(0.001,...keys.map(k=>+days[k]));
        body+='<div class="history">'+keys.map(k=>`<i title="${esc(k)} · ${fmt(+days[k],"kWh")}" style="height:${pct(100*days[k]/max)}%"></i>`).join("")+'</div>';
        body+=hint(tr("Recorded days","Καταγεγραμμένες ημέρες")+" · "+keys[0]+" – "+keys.at(-1));
      }else body+=hint(tr("Daily history needs readings at two consecutive midnights. Keep HA and the meter online.","Το ημερήσιο ιστορικό χρειάζεται ενδείξεις σε δύο διαδοχικά μεσάνυχτα. Κράτησε το HA και τον μετρητή σε λειτουργία."));
      body+=period;
      const prefix="sensor."+c.prefix+"_part_";
      for(const id of Object.keys(states).filter(k=>k.startsWith(prefix)).sort()){
        const key=id.slice(prefix.length);
        if(val("part_"+key)==null)continue;
        const label=c.labels?.[key]||(key==="unallocated"?tr("Unallocated","Υπόλοιπο"):states["sensor."+key]?.attributes.friendly_name||key);
        body+=row(label,kwh("part_"+key)+" · "+eur("cost_"+key));
      }
      if(meta.allocation_issue)body+=hint(meta.allocation_issue);
    }
    if(this.kind==="efficiency"){
      for(const [key,base,name,unit] of [["ev",100,tr("EV charging","Φόρτιση"),"€/100 km"],
        ["heat",1,tr("Heating","Θέρμανση"),"€/kWhₜₕ"]]){
        const cost=val(key+"_cost"), output=val(key+"_output");
        if(c.entities?.[key+"_cost"])body+=row(name,fmt(cost!=null && output>0?base*cost/output:null,unit,4));
      }
      if(!body)body=hint(tr("Set ev_cost and ev_output or heat_cost and heat_output in YAML.","Ορίστε τα ζεύγη αισθητήρων EV ή θέρμανσης στο YAML."));
      body+=hint(tr("Use cost and output from the same period.","Κόστος και απόδοση για το ίδιο διάστημα."));
    }
    if(this.kind==="solar" && val("production")==null)body=hint(tr("Solar readings unavailable. Check solar settings.","Λείπουν μετρήσεις παραγωγής. Ελέγξτε τις ρυθμίσεις φωτοβολταϊκών."));
    if(this.kind!=="efficiency" && !entity("total"))body=hint(tr("Check the supply prefix and configure billing.","Ελέγξτε το prefix και τη ρύθμιση χρέωσης."));
    else if(meta.issue && this.kind!=="efficiency")body+=hint(meta.issue);
    if(["bill","summary","price"].includes(this.kind)){
      const status=entity("rate_status")?.state;
      if(status==="estimated_rates")body=hint(tr("Estimated prices. Confirm monthly rates.","Προσωρινές τιμές. Επιβεβαίωσε τις μηνιαίες χρεώσεις."))+body;
      if(status==="missing_rates")body=hint(tr("Missing prices. Only consumption is available.","Λείπουν τιμές. Διατίθεται μόνο η κατανάλωση."))+body;
    }
    if(["summary","bill"].includes(this.kind) && meta.forecast_status==="estimated_rates")
      body+=hint(tr("Forecast uses provisional rates.","Η πρόβλεψη χρησιμοποιεί προσωρινές τιμές."));
    if(["summary","bill"].includes(this.kind) && meta.forecast_status==="missing_rates")
      body+=hint(tr("Missing rates for the forecast.","Λείπουν τιμές για την πρόβλεψη."));
    const title=c.title||(cycle && this.kind==="summary"?tr("Billing period","Περίοδος χρέωσης"):tr(...names[this.kind]));
    const html='<style>'+css+'</style><ha-card><header>'+logo+'<span>'+esc(title)+'</span>'+action+'</header>'+body+'</ha-card>';
    if(this.previous===html)return;
    this.previous=html;
    const opened=[...root.querySelectorAll("details[open]")].map(e=>e.id);
    root.innerHTML=html;
    opened.forEach(id=>root.getElementById(id)?.setAttribute("open",""));
    root.getElementById("budget")?.addEventListener("click",()=>this.dispatchEvent(new CustomEvent("hass-more-info",
      {detail:{entityId:this.id("monthly_budget")},bubbles:true,composed:true})));
    root.getElementById("go")?.addEventListener("click",()=>{
      const dest=new URL(c.navigation_path,location.origin);
      if(dest.origin!==location.origin || !String(c.navigation_path).startsWith("/"))return;
      history.pushState(null,"",dest.pathname+dest.search+dest.hash);
      window.dispatchEvent(new Event("location-changed"));
    });
  }
}
window.customCards=window.customCards||[];
for(const [kind,[name]] of Object.entries(names)){
  const type="energycost-"+kind;
  if(customElements.get(type))continue;
  customElements.define(type,class extends EnergyCard{get kind(){return kind;}});
  window.customCards.push({type,name:"EnergyCost · "+name,preview:true,description:"EnergyCost · "+name});
}
