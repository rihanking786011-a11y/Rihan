#!/usr/bin/env python3
"""
Rihan ka Personal AI Assistant (test version)

Kaise kaam karta hai:
- Aap message paste karte ho (Instagram / WhatsApp / Email / Normal sawal)
- Assistant jawab ka draft banata hai
- Spam/scam ya gusse wale message ko FLAG karta hai
- Payment/legal/commitment wale jawab bhejne se pehle aapse approval maangta hai

Zaroori: koi extra library install nahi karni. Sirf Python 3 aur API key chahiye.

Chalane ka tareeka (Android tablet, Termux):
    pkg install python
    export ANTHROPIC_API_KEY="yahan-apni-key-daalo"
    python rihan_assistant.py
"""

import json
import os
import sys
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-sonnet-5-5"
API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# ---------------------------------------------------------------
# Business info: yahan apni details bharo. Jo khali hai, assistant
# usko "check karke batata hoon" bolega (guess nahi karega).
# ---------------------------------------------------------------
BUSINESS_INFO = {
    "services": "Carpentry training, carpenter ka kaam, dairy farm se jude kaam",  # apni list yahan likho
    "prices": "",       # jaise: "Training fees: 5000/month" (khali = assistant price nahi batayega)
    "timing": "",       # jaise: "10am-7pm"
    "contact": "7417484053",
}

SYSTEM_PROMPT = f"""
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
- Services: {BUSINESS_INFO["services"] or "abhi set nahi hai"}
- Prices: {BUSINESS_INFO["prices"] or "abhi set nahi hai, price mat batao"}
- Timing: {BUSINESS_INFO["timing"] or "abhi set nahi hai"}
- Contact: {BUSINESS_INFO["contact"]}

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


def call_claude(history):
    """Claude API ko call karta hai (sirf standard library se)."""
    body = json.dumps(
        {
            "model": MODEL,
            "max_tokens": 1000,
            "system": SYSTEM_PROMPT,
            "messages": history,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "content-type": "application/json",
            "x-api-key": API_KEY,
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
    """Model ke jawab se JSON nikalta hai (fence ho to hata deta hai)."""
    cleaned = text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Agar JSON nahi mila to poora text hi reply maan lo
        return {
            "platform": "general",
            "reply": text.strip(),
            "needs_approval": False,
            "flag": "none",
            "note_for_rihan": "",
        }


def ask_platform():
    print("\nPlatform chuno:")
    print("  1) Instagram   2) WhatsApp   3) Email   4) Normal sawal   (Enter = auto-detect)")
    choice = input("Choice: ").strip()
    return {"1": "Instagram", "2": "WhatsApp", "3": "Email", "4": "Normal sawal"}.get(choice, "")


def main():
    if not API_KEY:
        print("ANTHROPIC_API_KEY set nahi hai.")
        print('Pehle chalao:  export ANTHROPIC_API_KEY="apni-key"')
        sys.exit(1)

    print("=== Rihan ka Personal Assistant ===")
    print("Message paste karo. Band karne ke liye 'exit' likho.\n")

    history = []

    while True:
        platform = ask_platform()
        sender = input("Kisne bheja (naam, optional): ").strip()
        message = input("Message: ").strip()
        if message.lower() in ("exit", "quit", "q"):
            print("Khuda hafiz!")
            break
        if not message:
            continue

        user_text = f"Platform: {platform or 'pata nahi, tum pehchano'}\n"
        if sender:
            user_text += f"Bhejne wala: {sender}\n"
        user_text += f"Message: {message}"

        # Har message independent hai, isliye history chhoti rakhte hain
        history.append({"role": "user", "content": user_text})
        history = history[-10:]

        try:
            raw = call_claude(history)
        except RuntimeError as e:
            print(f"\n[Error] {e}\n")
            history.pop()
            continue

        result = parse_result(raw)
        history.append({"role": "assistant", "content": raw})

        flag = result.get("flag", "none")
        note = result.get("note_for_rihan", "")
        reply = result.get("reply", "")

        print(f"\nPlatform pehchana: {result.get('platform')}")

        if flag != "none":
            print(f"\n[FLAG: {flag.upper()}] Rihan, dhyaan do!")
            if note:
                print(f"Note: {note}")

        if flag == "spam" or not reply:
            print("\nIs message ka jawab nahi diya gaya (spam/suspicious).\n")
            continue

        print("\n--- Jawab ka draft ---")
        print(reply)
        print("----------------------")

        if result.get("needs_approval"):
            print("\nYe important cheez hai (payment/legal/commitment).")
            ans = input("Bhejun? (y = haan, n = nahi, e = edit): ").strip().lower()
            if ans == "y":
                print("Approved. (Yahan se aap ise copy karke bhej sakte ho.)\n")
            elif ans == "e":
                edited = input("Naya jawab likho: ").strip()
                print(f"\nFinal jawab:\n{edited}\n")
            else:
                print("Jawab roka gaya.\n")
        else:
            if note and flag == "none":
                print(f"\nNote: {note}")
            print("\nJawab taiyar hai, copy karke bhej do.\n")


if __name__ == "__main__":
    main()
