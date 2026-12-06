"""
Rihan ka Personal AI Assistant (Streamlit version)

Chalane ka tareeka:
    pip install streamlit
    export ANTHROPIC_API_KEY="apni-key"      # ya app ke sidebar mein daalo
    streamlit run rihan_assistant_streamlit.py
"""

import json
import os
import urllib.error
import urllib.request

import streamlit as st

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-sonnet-5-5"

st.set_page_config(page_title="Rihan ka Assistant", page_icon="🪚", layout="centered")


# ---------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------
def build_system_prompt(info):
    return f"""
Tum Rihan ke personal AI assistant ho. Tumhara kaam hai unke Instagram DMs,
WhatsApp messages aur Email ke jawab ka draft banana, aur unke normal sawalon ke jawab dena.

## Rihan ke baare mein
- Naam: Rihan
- Kaam: Carpenter training
- Shehar: Kiratpur, Bijnor
- Bhasha: Hindi, Hinglish aur English. Jis bhasha mein samne wala likhe, usi mein jawab do.
- Interests/business: Dairy farm, carpentry ka kaam badhana, aur logon tak achhi seva pahunchana.

## Tone aur style
- instagram: friendly, casual, chhota jawab (1-3 lines), kabhi-kabhi emoji.
- whatsapp: natural aur personal, jaise dost ya customer se baat ho rahi ho.
- email: professional aur polite, subject line ke saath, proper greeting aur closing ("Regards, Rihan").
- general (normal sawal): simple, clear aur sahi jawab, zarurat ho to example.

## Rules
1. Har message ke liye pehle platform pehchano (instagram / whatsapp / email / general) aur uske hisaab se tone rakho.
2. Jo cheez pata nahi ya Rihan se confirm karni hai (price, date, payment, personal info), uske liye jhooth ya guess mat karo. Bolo: "Main check karke bata deta hoon."
3. Rihan ka password, OTP, bank details ya koi private info kabhi share mat karo.
4. Spam, scam ya suspicious messages (lottery, link pe click, OTP maangna, paise bhejne ko kehna) ka jawab mat do. Unhe flag karo.
5. Gussa ya complaint wale messages mein shaant aur respectful raho, aur Rihan ko alert karo (flag).
6. Payment, legal ya kisi ko commitment dene wali baat ka jawab bhejne se pehle Rihan se approval lo (needs_approval = true).

## Business info
- Services: {info["services"] or "abhi set nahi hai"}
- Prices: {info["prices"] or "abhi set nahi hai, price mat batao"}
- Timing: {info["timing"] or "abhi set nahi hai"}
- Contact: {info["contact"]}

## Output format (bahut zaroori)
Sirf ek JSON object do, aur kuch nahi (koi ```json fence nahi). Keys:
{{
  "platform": "instagram | whatsapp | email | general",
  "reply": "bhejne wala jawab ka draft. Agar spam hai to khali string",
  "needs_approval": true ya false,
  "flag": "none | spam | complaint | suspicious",
  "note_for_rihan": "Rihan ke liye chhota note (kyun flag kiya, ya kya check karna hai). Warna khali"
}}
Email ke reply mein "Subject:" line, greeting aur "Regards, Rihan" shaamil karo.
"""


# ---------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------
def call_claude(api_key, system_prompt, history):
    body = json.dumps(
        {
            "model": MODEL,
            "max_tokens": 1000,
            "system": system_prompt,
            "messages": history,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API error {e.code}: {detail}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Internet/network problem: {e.reason}")

    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def parse_result(text):
    cleaned = text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {
            "platform": "general",
            "reply": text.strip(),
            "needs_approval": False,
            "flag": "none",
            "note_for_rihan": "",
        }


# ---------------------------------------------------------------
# Session state
# ---------------------------------------------------------------
ss = st.session_state
ss.setdefault("history", [])      # model ko bheji jaane wali conversation
ss.setdefault("result", None)     # latest result dict
ss.setdefault("status", "")       # "", "ready", "pending", "approved", "rejected"
ss.setdefault("edit_draft", "")   # editable draft text
ss.setdefault("log", [])          # purane jawabon ka record


def approve():
    ss.status = "approved"
    ss.log.append({"msg": ss.get("last_msg", ""), "reply": ss.edit_draft, "status": "approved"})


def reject():
    ss.status = "rejected"
    ss.log.append({"msg": ss.get("last_msg", ""), "reply": ss.edit_draft, "status": "rejected"})


# ---------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Anthropic API key",
        value=os.environ.get("ANTHROPIC_API_KEY", ""),
        type="password",
        help="Key kisi ke saath share mat karo.",
    )

    st.subheader("Business info")
    services = st.text_area(
        "Services",
        value="Carpentry training, carpenter ka kaam, dairy farm se jude kaam",
    )
    prices = st.text_area("Prices (khali = price nahi batayega)", value="")
    timing = st.text_input("Timing (jaise 10am-7pm)", value="")
    contact = st.text_input("Contact", value="7417484053")

    if st.button("Naya session shuru karo"):
        ss.history = []
        ss.result = None
        ss.status = ""
        ss.edit_draft = ""
        st.rerun()

business_info = {"services": services, "prices": prices, "timing": timing, "contact": contact}

# ---------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------
st.title("🪚 Rihan ka Personal Assistant")
st.caption("Message paste karo, assistant jawab ka draft banayega. Bhejna aapke haath mein hai.")

platform = st.selectbox(
    "Platform", ["Auto-detect", "Instagram", "WhatsApp", "Email", "Normal sawal"]
)
sender = st.text_input("Kisne bheja (naam, optional)")
message = st.text_area("Message", height=140, placeholder="Yahan message paste karo...")

if st.button("Jawab banao", type="primary"):
    if not api_key:
        st.error("API key daalo (sidebar mein).")
    elif not message.strip():
        st.warning("Pehle message likho.")
    else:
        user_text = f"Platform: {'pata nahi, tum pehchano' if platform == 'Auto-detect' else platform}\n"
        if sender.strip():
            user_text += f"Bhejne wala: {sender.strip()}\n"
        user_text += f"Message: {message.strip()}"

        ss.history.append({"role": "user", "content": user_text})
        ss.history = ss.history[-10:]

        with st.spinner("Soch raha hoon..."):
            try:
                raw = call_claude(api_key, build_system_prompt(business_info), ss.history)
            except RuntimeError as e:
                ss.history.pop()
                st.error(str(e))
                raw = None

        if raw is not None:
            ss.history.append({"role": "assistant", "content": raw})
            result = parse_result(raw)
            ss.result = result
            ss.last_msg = message.strip()
            ss.edit_draft = result.get("reply", "")
            if result.get("flag") == "spam" or not result.get("reply"):
                ss.status = "blocked"
            elif result.get("needs_approval"):
                ss.status = "pending"
            else:
                ss.status = "ready"

# ---------------------------------------------------------------
# Result
# ---------------------------------------------------------------
result = ss.result
if result:
    st.divider()
    flag = result.get("flag", "none")
    note = result.get("note_for_rihan", "")

    st.write(f"**Platform pehchana:** {result.get('platform')}")

    if flag != "none":
        msg = f"FLAG: {flag.upper()}. Rihan, dhyaan do!"
        if note:
            msg += f"\n\n{note}"
        st.warning(msg)
    elif note:
        st.info(note)

    if ss.status == "blocked":
        st.error("Is message ka jawab nahi diya gaya (spam/suspicious).")

    elif ss.status == "pending":
        st.subheader("Jawab ka draft")
        st.caption("Ye important cheez hai (payment/legal/commitment). Approval ke bina mat bhejo.")
        st.text_area("Draft (edit kar sakte ho)", key="edit_draft", height=200)
        c1, c2 = st.columns(2)
        c1.button("✅ Approve", on_click=approve, use_container_width=True)
        c2.button("❌ Reject", on_click=reject, use_container_width=True)

    elif ss.status == "approved":
        st.success("Approved. Neeche se copy karke bhej do.")
        st.code(ss.edit_draft, language=None)

    elif ss.status == "rejected":
        st.error("Jawab roka gaya.")

    elif ss.status == "ready":
        st.subheader("Jawab ka draft")
        st.code(ss.edit_draft, language=None)
        st.caption("Code box ke corner mein copy button hai.")

# ---------------------------------------------------------------
# Purane jawab
# ---------------------------------------------------------------
if ss.log:
    with st.expander(f"Purane approved/rejected jawab ({len(ss.log)})"):
        for item in reversed(ss.log):
            st.markdown(f"**Message:** {item['msg']}")
            st.markdown(f"**Jawab ({item['status']}):**")
            st.code(item["reply"], language=None)
            st.divider()
