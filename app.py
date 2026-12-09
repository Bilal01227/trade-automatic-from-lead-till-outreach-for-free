import os, re, sqlite3, smtplib, ssl
from pathlib import Path
from datetime import date, timedelta, datetime
from email.message import EmailMessage
from urllib.parse import urlparse
import pandas as pd
import streamlit as st
from tradeflow.lead_updates import prepare_lead_updates

DB=Path("data/tradeflow.db")
UPDATE_SQL = {
    "company": "UPDATE leads SET company=? WHERE id=?",
    "contact": "UPDATE leads SET contact=? WHERE id=?",
    "email": "UPDATE leads SET email=? WHERE id=?",
    "phone": "UPDATE leads SET phone=? WHERE id=?",
    "website": "UPDATE leads SET website=? WHERE id=?",
    "domain": "UPDATE leads SET domain=? WHERE id=?",
    "country": "UPDATE leads SET country=? WHERE id=?",
    "industry": "UPDATE leads SET industry=? WHERE id=?",
    "product": "UPDATE leads SET product=? WHERE id=?",
    "source": "UPDATE leads SET source=? WHERE id=?",
    "notes": "UPDATE leads SET notes=? WHERE id=?",
    "status": "UPDATE leads SET status=? WHERE id=?",
    "next_followup": "UPDATE leads SET next_followup=? WHERE id=?",
    "optout": "UPDATE leads SET optout=? WHERE id=?",
    "score": "UPDATE leads SET score=? WHERE id=?",
}
def db():
    DB.parent.mkdir(exist_ok=True)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY,company TEXT,contact TEXT,email TEXT,phone TEXT,website TEXT,domain TEXT,country TEXT,industry TEXT,product TEXT,source TEXT,notes TEXT,status TEXT DEFAULT 'New',score INTEGER DEFAULT 0,next_followup TEXT DEFAULT '',optout INTEGER DEFAULT 0,created TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY,lead_id INTEGER,event TEXT,details TEXT,created TEXT)""")
    c.commit(); return c
def clean(v): return "" if pd.isna(v) else re.sub(r"\s+"," ",str(v)).strip()
def email_ok(v): return bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+",clean(v)))
def site(v):
    v=clean(v)
    if not v:return ""
    if not v.startswith(("http://","https://")):v="https://"+v
    p=urlparse(v); return "https://"+p.hostname.lower() if p.hostname and "." in p.hostname else ""
def score(x):
    return min(100,15*bool(x.get("company"))+25*email_ok(x.get("email",""))+15*bool(x.get("website"))+10*bool(x.get("country"))+10*bool(x.get("industry"))+10*bool(x.get("product"))+10*bool(x.get("contact"))+5*bool(x.get("phone")))
def all_leads():
    with db() as c:return [dict(x) for x in c.execute("SELECT * FROM leads ORDER BY score DESC,id DESC")]
def log(i,e,d=""):
    with db() as c:c.execute("INSERT INTO activity(lead_id,event,details,created) VALUES(?,?,?,?)",(i,e,d,datetime.now().isoformat(timespec="seconds")))
def add(row):
    row={k:clean(row.get(k,"")) for k in ["company","contact","email","phone","website","country","industry","product","source","notes"]}
    row["email"]=row["email"].lower(); row["website"]=site(row["website"]); row["domain"]=urlparse(row["website"]).hostname if row["website"] else ""
    row["score"]=score(row); row["created"]=date.today().isoformat()
    with db() as c:
        if row["email"] and c.execute("SELECT 1 FROM leads WHERE lower(email)=?",(row["email"],)).fetchone():return False
        if not row["email"] and row["domain"] and c.execute("SELECT 1 FROM leads WHERE domain=? AND lower(company)=lower(?)",(row["domain"],row["company"])).fetchone():return False
        c.execute(
            "INSERT INTO leads (company,contact,email,phone,website,domain,country,industry,product,source,notes,score,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (row["company"],row["contact"],row["email"],row["phone"],row["website"],row["domain"],
             row["country"],row["industry"],row["product"],row["source"],row["notes"],row["score"],row["created"])
        )
    return True
def update(i,**kw):
    with db() as c:
        current = c.execute("SELECT * FROM leads WHERE id=?", (i,)).fetchone()
        if current is None:
            raise KeyError(f"Lead not found: {i}")
        normalized = prepare_lead_updates(dict(current), kw)
        for key, value in normalized.items():
            statement = UPDATE_SQL.get(key)
            if statement is None:
                raise ValueError(f"Unsupported lead field: {key}")
            c.execute(statement, (value, i))
        changed_fields = ", ".join(sorted(kw)) or "score"
        c.execute(
            "INSERT INTO activity(lead_id,event,details,created) VALUES(?,?,?,?)",
            (i, "Lead updated", f"Updated fields: {changed_fields}", datetime.now().isoformat(timespec="seconds"))
        )
def template(x,kind,sender,company,offer):
    first=(x.get("contact") or "there").split()[0]
    if kind=="Supplier / distributor":
        subj=f"Distribution opportunity for {x.get('company') or 'your business'}"
        body=f"Hi {first},\n\nI came across {x.get('company') or 'your business'} while researching companies in {x.get('country') or 'your market'} operating in {x.get('industry') or 'this sector'}.\n\nWe work with partners on {offer}. Are you currently reviewing suppliers or distribution opportunities related to {x.get('product') or 'your product categories'}?\n\nWould a short introduction be useful? If this is not relevant, let me know and I will not follow up.\n\nBest regards,\n{sender}\n{company}"
    elif kind=="Buyer enquiry":
        subj=f"Supply enquiry for {x.get('company') or 'your company'}"
        body=f"Hello {first},\n\nI am contacting you because {x.get('company') or 'your company'} operates in {x.get('industry') or 'your sector'} in {x.get('country') or 'your market'}. Could you point me to the person responsible for sourcing {x.get('product') or 'these products'}?\n\nI would be glad to share a concise product and pricing overview if there is a fit.\n\nRegards,\n{sender}\n{company}"
    else:
        subj=f"Following up — {x.get('company') or 'business enquiry'}"
        body=f"Hi {first},\n\nI wanted to follow up on my earlier note about {x.get('product') or 'potential cooperation'} with {x.get('company') or 'your team'}. If this is relevant, I can send a short overview. If someone else handles this, I would appreciate being pointed in the right direction.\n\nBest,\n{sender}\n{company}"
    return subj,body
def send(to,subj,body):
    m=EmailMessage();m["From"]=os.environ["SMTP_FROM"];m["To"]=to;m["Subject"]=subj;m.set_content(body)
    host=os.environ["SMTP_HOST"];port=int(os.getenv("SMTP_PORT","587"));ctx=ssl.create_default_context()
    with smtplib.SMTP(host,port,timeout=25) as s:
        s.starttls(context=ctx);s.login(os.environ["SMTP_USERNAME"],os.environ["SMTP_PASSWORD"]);s.send_message(m)

st.set_page_config(page_title="TradeFlow",page_icon="📈",layout="wide")
st.title("📈 TradeFlow")
st.caption("Free B2B lead-to-outreach workspace • Local SQLite • No paid enrichment APIs")
pages=["Dashboard","Discover Leads","Import Leads","Lead Desk","Campaign Studio","Pipeline","Settings"]
page=st.sidebar.radio("Workspace",pages)
leads=all_leads()
if page=="Discover Leads":
    st.subheader("Free business discovery and official registries")
    source=st.radio("Discovery source",["OpenStreetMap","Official business registries"],horizontal=True)
    if source=="OpenStreetMap":
        st.caption("Find businesses mapped in OpenStreetMap. Coverage varies by city and category. [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/).")
        place=st.text_input("City, region or place",placeholder="e.g. Houston, Texas, USA")
        a,b=st.columns(2)
        radius=a.slider("Search radius (metres)",500,50000,10000,500)
        limit=b.slider("Maximum businesses",10,300,100,10)
        enrich=st.checkbox("Visit listed business websites for publicly posted email/phone (robots.txt checked; slower)",value=False)
        if st.button("Discover businesses",type="primary",disabled=not place.strip()):
            from tradeflow.discovery import discover, extract_public_contacts
            with st.spinner("Searching Nominatim and OpenStreetMap Overpass…"):
                try:
                    location, found=discover(place.strip(),radius,limit)
                    if enrich:
                        progress=st.progress(0)
                        for idx,row in enumerate(found):
                            if row.get("website") and not row.get("email"):
                                try: row.update({k:v for k,v in extract_public_contacts(row["website"]).items() if v})
                                except Exception: pass
                            progress.progress((idx+1)/max(1,len(found)))
                    st.session_state["discovery_rows"]=found
                    st.session_state["discovery_location"]=location["display_name"]
                    st.success(f"Found {len(found)} businesses around {location['display_name']}.")
                except Exception as ex: st.error(str(ex))
    else:
        from tradeflow.registries import PROVIDERS, search_registry
        st.caption("Search official registry records. These are legal-entity research leads, not proof of buying intent. Public registries often do not publish email addresses.")
        provider=st.selectbox("Registry",list(PROVIDERS))
        query=st.text_input("Company name or keyword",placeholder="e.g. industrial machinery")
        a,b=st.columns(2)
        limit=a.slider("Maximum records",5,100,50,5)
        api_key=""
        sec_ua=""
        if provider=="United Kingdom — Companies House":
            api_key=st.text_input("Free Companies House API key",type="password",help="Create a free API key through the official Companies House developer portal. It is used only for this search.")
            st.caption("[Get a free Companies House API key](https://developer.company-information.service.gov.uk/)")
        elif provider=="United States — SEC EDGAR":
            sec_ua=st.text_input("SEC User-Agent with contact email",placeholder="TradeFlow/1.0 contact: you@example.com")
            st.caption("SEC EDGAR covers public reporting issuers, not every US business.")
        if st.button("Search official registry",type="primary",disabled=not query.strip()):
            with st.spinner(f"Searching {provider}…"):
                try:
                    found=search_registry(provider,query,limit,api_key,sec_ua)
                    st.session_state["discovery_rows"]=found
                    st.session_state["discovery_location"]=provider+" — "+query
                    st.success(f"Found {len(found)} registry records.")
                except Exception as ex: st.error(str(ex))
        st.caption("Free sources: Norway Brønnøysund, Finland PRH, global GLEIF, UK Companies House (free key), and US SEC EDGAR (contact User-Agent required).")
    found=st.session_state.get("discovery_rows",[])
    if found:
        st.caption("Source: "+st.session_state.get("discovery_location",""))
        preview=pd.DataFrame(found)
        st.dataframe(preview,use_container_width=True,hide_index=True)
        if st.button("Save new leads to TradeFlow",type="primary"):
            added=skipped=0
            for row in found:
                if add(row): added+=1
                else: skipped+=1
            st.success(f"Saved {added} new leads; skipped {skipped} duplicates.")
            st.session_state.pop("discovery_rows",None)
        st.download_button("Download discovered leads CSV",preview.to_csv(index=False),"tradeflow_discovered_leads.csv","text/csv")
    st.divider()
    st.subheader("Recurring OpenStreetMap discovery")
    st.code('python -m tradeflow.worker --place "Houston, Texas" --radius 15000 --limit 100 --every-hours 24 --enrich-websites')
    st.caption("Keep the process running or schedule it with Windows Task Scheduler / cron.")
    st.subheader("Command-line official registry searches")
    st.code('python -m tradeflow.registry_worker --provider "Norway — Brønnøysund" --query "industrial"\npython -m tradeflow.registry_worker --provider "Global — GLEIF" --query "logistics"\npython -m tradeflow.registry_worker --provider "United Kingdom — Companies House" --query "engineering"')
    st.warning("No login bypass, private-data scraping, email guessing or unattended bulk email. Follow each registry's terms, attribution and rate limits.")
elif page=="Dashboard":
    a,b,c,d,e=st.columns(5)
    a.metric("Total leads",len(leads));b.metric("Valid email syntax",sum(email_ok(x["email"]) for x in leads));c.metric("Contacted",sum(x["status"] in ["Contacted","Replied","Customer"] for x in leads));d.metric("Opt-outs",sum(x["optout"] for x in leads));e.metric("Follow-ups due",sum(bool(x["next_followup"]) and x["next_followup"]<=date.today().isoformat() and not x["optout"] for x in leads))
    st.subheader("Pipeline")
    if leads:
        df=pd.DataFrame(leads);st.bar_chart(df.status.value_counts());st.dataframe(df[["company","contact","email","country","industry","score","status"]].head(15),use_container_width=True,hide_index=True)
    else:st.info("Import a trade directory, exhibitor list or CRM CSV to start.")
    st.markdown("**Workflow:** Source permitted public business contacts → Import → Clean → Qualify → Personalize → Review → Outreach → Follow up.")
elif page=="Import Leads":
    st.subheader("Import prospect list")
    f=st.file_uploader("Upload CSV or Excel",type=["csv","xlsx"])
    if f:
        raw=pd.read_csv(f) if f.name.endswith(".csv") else pd.read_excel(f)
        st.write(f"{len(raw)} rows detected");st.dataframe(raw.head(5),use_container_width=True)
        aliases={"company":["company","company_name","business","business_name","organization","name"],"contact":["contact","contact_name","person","full_name"],"email":["email","email_address","business_email"],"phone":["phone","telephone"],"website":["website","url","company_website"],"country":["country","location"],"industry":["industry","sector","category"],"product":["product","products","trade"],"source":["source","lead_source"],"notes":["notes","description"]}
        norm={re.sub(r"[^a-z0-9]+","_",str(x).lower()).strip("_"):x for x in raw.columns};mapping={}
        cols=st.columns(3)
        for j,(field,als) in enumerate(aliases.items()):
            match=next((norm[a] for a in als if a in norm),None)
            opts=["— Skip —"]+list(raw.columns)
            mapping[field]=cols[j%3].selectbox(field.title(),opts,index=opts.index(match) if match in opts else 0,key="map"+field)
        if st.button("Import and deduplicate",type="primary"):
            n=skip=0
            for _,r in raw.iterrows():
                item={k:(clean(r[v]) if v!="— Skip —" else "") for k,v in mapping.items()}
                if add(item):n+=1
                else:skip+=1
            st.success(f"Added {n}; skipped {skip} duplicates.")
    st.download_button("Download CSV template",pd.DataFrame([{"company":"Example Trading Co","contact":"Alex Morgan","email":"alex@example.com","website":"example.com","country":"United States","industry":"Industrial equipment","product":"Pumps","source":"Trade directory"}]).to_csv(index=False),"tradeflow_template.csv","text/csv")
elif page=="Lead Desk":
    q=st.text_input("Search leads");items=[x for x in leads if not q or q.lower() in " ".join(str(x.get(k,"")) for k in ["company","contact","email","country","industry"]).lower()]
    if items:
        df=pd.DataFrame(items);st.dataframe(df[["id","company","contact","email","country","industry","score","status","optout"]],use_container_width=True,hide_index=True)
        i=st.selectbox("Select lead",df.id.tolist(),format_func=lambda z:next(x["company"] for x in items if x["id"]==z));x=next(z for z in items if z["id"]==i)
        with st.form("edit"):
            co=st.text_input("Company",x["company"]);ct=st.text_input("Contact",x["contact"]);em=st.text_input("Email",x["email"]);ph=st.text_input("Phone",x["phone"]);web=st.text_input("Website",x["website"]);country=st.text_input("Country",x["country"]);ind=st.text_input("Industry",x["industry"]);prod=st.text_input("Product",x["product"]);src=st.text_input("Source",x["source"]);notes=st.text_area("Notes",x["notes"]);status=st.selectbox("Stage",["New","Qualified","Draft Ready","Contacted","Replied","Customer","Not a Fit"],index=["New","Qualified","Draft Ready","Contacted","Replied","Customer","Not a Fit"].index(x["status"]));follow=st.date_input("Next follow-up",date.fromisoformat(x["next_followup"]) if x["next_followup"] else date.today()+timedelta(days=3));opt=st.checkbox("Opted out — never contact",bool(x["optout"]))
            if st.form_submit_button("Save changes"):
                update(i,company=co,contact=ct,email=em,phone=ph,website=web,country=country,industry=ind,product=prod,source=src,notes=notes,status=status,next_followup=follow.isoformat(),optout=int(opt));st.rerun()
        with st.expander("Activity"):
            with db() as c:hist=[dict(z) for z in c.execute("SELECT * FROM activity WHERE lead_id=? ORDER BY id DESC",(i,))]
            st.write(hist or "No activity yet.");note=st.text_input("Log activity",key="note")
            if st.button("Add activity"):
                log(i,"Note",note);st.rerun()
        st.download_button("Export filtered leads",df.to_csv(index=False),"tradeflow_leads.csv","text/csv")
    else:st.info("No leads found.")
elif page=="Campaign Studio":
    st.subheader("Personalized outreach")
    eligible=[x for x in leads if not x["optout"] and email_ok(x["email"])]
    if not eligible:st.info("No eligible leads. Import leads with email addresses and check opt-out status.")
    else:
        a,b=st.columns(2);countries=["All"]+sorted({x["country"] for x in eligible if x["country"]});industries=["All"]+sorted({x["industry"] for x in eligible if x["industry"]})
        country=a.selectbox("Country",countries);industry=b.selectbox("Industry",industries)
        seg=[x for x in eligible if (country=="All" or x["country"]==country) and (industry=="All" or x["industry"]==industry)]
        st.caption(f"{len(seg)} matching eligible contacts")
        kind=st.selectbox("Template",["Supplier / distributor","Buyer enquiry","Follow-up"]);sender=st.text_input("Your name","Your Name");company=st.text_input("Your company","Your Company");offer=st.text_input("Your offer","reliable supply and responsive business support")
        x=st.selectbox("Preview lead",seg,format_func=lambda z:f'{z["company"]} — {z["email"]}');subj,body=template(x,kind,sender,company,offer)
        st.text_input("Subject",subj);st.text_area("Message",body,height=260)
        st.download_button("Download preview",f"Subject: {subj}\n\n{body}".encode(),"outreach_draft.txt","text/plain")
        if st.button("Mark preview lead as Draft Ready"):
            update(x["id"],status="Draft Ready");st.rerun()
        if st.button("Export all segment drafts"):
            out=[]
            for z in seg:
                s,bod=template(z,kind,sender,company,offer);out.append({"lead_id":z["id"],"company":z["company"],"email":z["email"],"subject":s,"body":bod})
            st.session_state["draft_export"]=pd.DataFrame(out).to_csv(index=False)
        if st.session_state.get("draft_export"):st.download_button("Download segment drafts CSV",st.session_state["draft_export"],"campaign_drafts.csv","text/csv")
        st.divider();st.subheader("Optional SMTP sending")
        configured=all(os.getenv(k) for k in ["SMTP_HOST","SMTP_USERNAME","SMTP_PASSWORD","SMTP_FROM"])
        if configured:
            limit=st.slider("Maximum recipients in one batch",1,min(10,len(seg)),min(3,len(seg)))
            confirm=st.checkbox("I confirm each recipient is appropriate to contact, has not opted out, and this message complies with applicable laws and provider rules.")
            if st.button("Send reviewed batch",disabled=not confirm):
                sent=failed=0
                for z in seg[:limit]:
                    s,bod=template(z,kind,sender,company,offer)
                    try:send(z["email"],s,bod);update(z["id"],status="Contacted");log(z["id"],"Email sent",s);sent+=1
                    except Exception as ex:log(z["id"],"Email failed",str(ex)[:250]);failed+=1
                st.success(f"Sent {sent}; failed {failed}.")
        else:st.info("SMTP not configured. Draft generation and CSV export work without credentials. See README for optional setup.")
elif page=="Pipeline":
    if leads:
        df=pd.DataFrame(leads);due=[x for x in leads if x["next_followup"] and x["next_followup"]<=date.today().isoformat() and not x["optout"]]
        st.metric("Follow-ups due",len(due))
        if due:st.dataframe(pd.DataFrame(due)[["id","company","contact","email","next_followup","status"]],use_container_width=True,hide_index=True)
        st.bar_chart(df.status.value_counts());st.dataframe(df[["id","company","email","score","status","next_followup"]],use_container_width=True,hide_index=True)
        st.download_button("Export pipeline",df.to_csv(index=False),"tradeflow_pipeline.csv","text/csv")
    else:st.info("Pipeline is empty.")
else:
    st.subheader("Configuration and privacy")
    st.write("All lead records and activity are stored locally in data/tradeflow.db. No paid APIs or third-party enrichment services are called.")
    st.code("SMTP_HOST=smtp.example.com\nSMTP_PORT=587\nSMTP_USERNAME=you@example.com\nSMTP_PASSWORD=app-password\nSMTP_FROM=you@example.com")
    st.caption("Set SMTP variables in your environment before starting Streamlit. Never commit passwords. Sending is optional and capped at 10 recipients per batch.")
    st.warning("Import only business contact information you are entitled to use. Respect directory terms, privacy laws and anti-spam rules. Honor opt-outs immediately. Email syntax checks do not prove deliverability.")
    if st.checkbox("I understand this permanently deletes all local leads and activity"):
        if st.button("Delete local database"):
            with db() as c:c.execute("DELETE FROM activity");c.execute("DELETE FROM leads")
            st.success("Local records deleted.")
