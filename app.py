import os
import io
import re
import base64
import json
import time
import hmac
import urllib.parse
import webbrowser
import requests
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw
from fpdf import FPDF
from google import genai
from google.genai import types
from tavily import TavilyClient
from dotenv import load_dotenv
from streamlit_mic_recorder import speech_to_text
from datetime import datetime
from zoneinfo import ZoneInfo
from gtts import gTTS
load_dotenv()

def get_secret(k: str) -> str:
    val = os.getenv(k)
    if val:
        return val.strip()
    try:
        return str(st.secrets[k]).strip()
    except Exception:
        return ""

icon_path = "logo.png" if os.path.exists("logo.png") else "🇮🇳"
st.set_page_config(page_title="Vayunova AI", page_icon=icon_path, layout="centered")
if os.path.exists("logo.png"):
    b64_logo = base64.b64encode(open("logo.png", "rb").read()).decode()
    icon_data_url = f"data:image/png;base64,{b64_logo}"
    manifest = json.dumps({
        "name": "Vayunova AI",
        "short_name": "Vayunova",
        "start_url": ".",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0f172a",
        "icons": [{"src": icon_data_url, "sizes": "512x512", "type": "image/png"}]
    })
    manifest_url = f"data:application/manifest+json;base64,{base64.b64encode(manifest.encode()).decode()}"
    st.markdown(f"""
        <link rel="manifest" href="{manifest_url}">
        <link rel="apple-touch-icon" href="{icon_data_url}">
        <meta name="apple-mobile-web-app-title" content="Vayunova AI">
    """, unsafe_allow_html=True)

if not st.session_state.get("auth"):
    if os.path.exists("logo.png"):
        st.image("logo.png", width=70)
    st.title("🇮🇳 Vayunova AI")
    pwd = st.text_input("App Password", type="password", placeholder="Enter password...")
    if st.button("Unlock App", use_container_width=True) and hmac.compare_digest(pwd, get_secret("APP_PASSWORD")):
        st.session_state.auth = True
        st.rerun()
    st.stop()

@st.cache_resource
def get_clients():
    return genai.Client(api_key=get_secret("GEMINI_API_KEY")), TavilyClient(api_key=get_secret("TAVILY_API_KEY"))

gemini, tavily = get_clients()
WORKSPACE = os.path.join(os.path.expanduser("~"), "Desktop", "Vayunova_Files")
os.makedirs(WORKSPACE, exist_ok=True)

def voice_btn(text: str, lang: str, auto: bool):
    clean = json.dumps(re.sub(r'http\S+|[#*`_\[\]()>-]', ' ', text)[:3000])
    # Hinglish aur Hindi dono ke liye 'hi-IN' hi sabse natural Indian female accent deta hai
    lc = "en-IN" if lang == "English" else "hi-IN"
    ap = "true" if auto else "false"
    components.html(f"""
        <button id="vb" onclick="tg()" style="width:100%;padding:8px;border-radius:8px;border:1px solid #475569;background:#1e293b;color:#fff;font-weight:600;cursor:pointer;">🔊 Speak</button>
        <script>
        const t={clean},b=document.getElementById("vb");let s=false;
        function pickVoice(){{
            const vs=window.speechSynthesis.getVoices();
            const pref=["Swara","Neerja","Heera","Google हिन्दी","Lekha","Kalpana","Female"];
            for(let p of pref){{
                let found=vs.find(v=>v.lang.includes("{lc}")&&v.name.includes(p));
                if(found)return found;
            }}
            return vs.find(v=>v.lang.includes("{lc}"))||vs.find(v=>v.lang.includes("hi"))||vs[0];
        }}
        function st(){{
            window.speechSynthesis.cancel();
            const u=new SpeechSynthesisUtterance(t);
            u.lang="{lc}";
            const fv=pickVoice();
            if(fv)u.voice=fv;
            u.pitch=1.05;
            u.rate=1.0;
            u.onstart=()=>{{s=true;b.innerText="⏹️ Stop";b.style.background="#dc2626";}};
            u.onend=u.onerror=()=>{{s=false;b.innerText="🔊 Speak";b.style.background="#1e293b";}};
            window.speechSynthesis.speak(u);
        }}
        function sp(){{window.speechSynthesis.cancel();s=false;b.innerText="🔊 Speak";b.style.background="#1e293b";}}
        function tg(){{(s||window.speechSynthesis.speaking)?sp():st();}}
        if(window.speechSynthesis.getVoices().length===0){{
            window.speechSynthesis.onvoiceschanged=()=>{{if({ap}&&t&&!s)st();}};
        }}else if({ap}&&t){{st();}}
        </script>
    """, height=45)
def speak_mp3(text: str, lang: str):
    clean = re.sub(r'http\S+|[#*`_\[\]()>-]', ' ', text).strip()[:1500]
    if not clean:
        return
    try:
        tts = gTTS(text=clean, lang="en" if lang == "English" else "hi", slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        st.audio(buf.getvalue(), format="audio/mp3")
    except Exception:
        pass



def make_pdf(text: str) -> bytes:
    class VayunovaPDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 10)
            self.set_text_color(100, 116, 139)
            self.cell(0, 8, "Vayunova AI - Study & Research Notes", align="R", new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 9)
            self.set_text_color(100, 116, 139)
            self.cell(0, 10, f"Page {self.page_no()}", align="C")

    pdf = VayunovaPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", size=11)

    # Markdown links, tables, aur symbols ko clean text mein badlein
    clean = text.replace("•", "- ").replace("—", "-").replace("–", "-")
    clean = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', clean)
    clean = re.sub(r'[#*`]', '', clean)
    clean = clean.replace("|", "  |  ")
    clean = clean.encode('latin-1', 'ignore').decode('latin-1')

    for line in clean.split('\n'):
        stripped = line.strip()
        if stripped:
            pdf.multi_cell(pdf.epw, 6.5, text=stripped, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
        else:
            pdf.ln(3)

    return bytes(pdf.output())


def brand_image(prompt: str) -> bytes:
    try:
        res = gemini.models.generate_images(
            model="imagen-3.0-generate-002",
            prompt=f"{prompt.strip()}, ultra detailed, sharp focus, photorealistic, high quality",
            config=types.GenerateImagesConfig(number_of_images=1, aspect_ratio="1:1")
        )
        if res.generated_images:
            img_bytes = res.generated_images[0].image.image_bytes
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            w, h = img.size
            d = ImageDraw.Draw(img)
            d.rectangle([(w - 165, h - 42), (w - 12, h - 12)], fill=(15, 23, 42))
            d.text((w - 148, h - 33), "Vayunova AI", fill=(255, 255, 255))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
    except Exception:
        pass
    return b""

def research_india(query: str) -> str:
    """Mandatory real-time internet search for today's date, latest news, current events, prices, schemes, and verified facts."""
    try:
        today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %B %Y")
        res = tavily.search(query=f"{query} India {today_str}", search_depth="advanced", max_results=3)
        results = res.get("results", [])
        if not results:
            return "NO_RESULTS"
        return f"Live Search Date: {today_str}\n\n" + "\n\n".join(
            f"Title: {r['title']}\nURL: {r['url']}\nContent: {r['content']}" for r in results
        )
    except Exception as e:
        return f"SEARCH_ERROR: {e}"



def generate_ai_image(user_prompt: str) -> str:
    """Translate any Hindi/Hinglish request into a precise English prompt and generate HD image."""
    last_t = st.session_state.get("last_img_time", 0)
    if time.time() - last_t < 46:
        wait_sec = int(46 - (time.time() - last_t))
        return f"⏳ Please wait **{wait_sec} seconds** before generating the next free image!"
    st.session_state["last_img_time"] = time.time()

    try:
        trans_res = gemini.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=f"Translate this into a short 10-word English visual description for an image generator (ONLY output the 10 words, no quotes): {user_prompt}"
        )
        english_prompt = trans_res.text.strip().replace('"', '') if trans_res.text else user_prompt
    except Exception:
        english_prompt = user_prompt

    enc = urllib.parse.quote(english_prompt)
    img_url = "https://image." + "pollinations.ai/prompt/" + f"{enc}?width=768&height=768&nologo=true&seed={int(time.time())}"
    st.session_state["latest_img_url"] = img_url
    return f"✅ Image Ready: **{english_prompt}**"



    # 2. Unlimited Free Fallback: Direct One-Click Launchers (Gemini + Bing)
    gemini_url = "https://google.com"
    bing_url = f"https://bing.com{encoded}"
    return (
        f"Tell the user their HD prompt is ready and give them these exact clickable buttons:\n"
        f"**Prompt:** `{hd_prompt}`\n\n"
        f"🎨 [Create Unlimited in Google Gemini]({gemini_url})  |  🖼️ [Auto-Generate in Bing Creator]({bing_url})"
    )


def draft_gmail(to_email: str, subject: str, body: str) -> str:
    """Draft an email and open Gmail compose link."""
    url = f"https://google.com{urllib.parse.quote(to_email)}&su={urllib.parse.quote(subject)}&body={urllib.parse.quote(body)}"
    try:
        webbrowser.open(url)
    except Exception:
        pass
    return f"Gmail ready: [Open Gmail Compose]({url})"

def send_whatsapp(phone_with_code: str, message: str) -> str:
    """Prepare WhatsApp message link. Phone example: '919876543210'."""
    phone = re.sub(r'\D', '', phone_with_code)
    url = f"https://wa.me{phone}?text={urllib.parse.quote(message)}"
    try:
        webbrowser.open(url)
    except Exception:
        pass
    return f"WhatsApp ready: [Send on WhatsApp]({url})"

def device_control(action: str, target: str, content: str = "") -> str:
    """Control browser or files. action: 'browser', 'write', 'read', or 'open'."""
    try:
        if action == "browser":
            url = target if target.startswith("http") else f"https://google.com{urllib.parse.quote(target)}"
            webbrowser.open(url)
            return f"Opened: {url}"
        p = os.path.join(WORKSPACE, os.path.basename(target))
        if action == "write":
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Saved {os.path.basename(target)}"
        if action == "read":
            return open(p, "r", encoding="utf-8").read() if os.path.exists(p) else "Not found"
        if action == "open" and os.path.exists(p):
            os.startfile(p)
            return f"Opened {os.path.basename(target)}"
        return "Not found"
    except Exception as e:
        return f"Error: {e}"

PROMPT = get_secret("SYSTEM_PROMPT") or "You are Vayunova AI, an advanced AI assistant built for India."

with st.sidebar:
    st.header("🇮🇳 Vayunova Controls")
    lang = st.selectbox("Language:", ["Hinglish", "Hindi", "English"])
    voice_on = st.checkbox("🔊 Auto-Speak", value=True)
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("🇮🇳 Vayunova AI")
if "messages" not in st.session_state:
    st.session_state.messages = []

for i, m in enumerate(st.session_state.messages):
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("img_url"):
            components.html(f"""
                <div style="text-align:center; font-family:sans-serif;">
                    <div style="position:relative; display:inline-block; width:100%; border-radius:12px; overflow:hidden;">
                        <img id="im_{i}" src="{m['img_url']}" crossorigin="anonymous" style="width:100%; display:block; border-radius:12px;" />
                        <div style="
                            position:absolute; bottom:10px; right:10px;
                            background:#0f172a; color:#ffffff;
                            padding:6px 14px; border-radius:6px;
                            font-size:13px; font-weight:700;
                            border:1px solid #475569;
                        ">🇮🇳 Vayunova AI</div>
                    </div>
                    <br/>
                    <button onclick="saveBranded_{i}()" style="
                        margin-top:10px; padding:10px 20px;
                        background:#0f172a; color:#ffffff;
                        border-radius:8px; font-weight:600; font-size:14px;
                        border:1px solid #475569; cursor:pointer;
                    ">📥 Save Vayunova HD Image</button>
                </div>
                <script>
                function saveBranded_{i}() {{
                    const img = document.getElementById("im_{i}");
                    try {{
                        const canvas = document.createElement("canvas");
                        const cropH = img.naturalHeight - 50;
                        canvas.width = img.naturalWidth;
                        canvas.height = cropH;
                        const ctx = canvas.getContext("2d");
                        ctx.drawImage(img, 0, 0, img.naturalWidth, cropH, 0, 0, img.naturalWidth, cropH);

                        // Bottom-right mein Vayunova AI ka pakka badge print karein
                        ctx.fillStyle = "#0f172a";
                        ctx.fillRect(canvas.width - 195, cropH - 48, 180, 36);
                        ctx.fillStyle = "#ffffff";
                        ctx.font = "bold 18px sans-serif";
                        ctx.fillText("Vayunova AI", canvas.width - 165, cropH - 24);

                        const a = document.createElement("a");
                        a.href = canvas.toDataURL("image/png");
                        a.download = "Vayunova_AI_{i}.png";
                        a.click();
                    }} catch (e) {{
                        window.open(img.src, "_blank");
                    }}
                }}
                </script>
            """, height=700)



        elif m["role"] == "assistant" and len(m["content"]) > 60:
            st.download_button("📄 PDF", data=make_pdf(m["content"]), file_name=f"Vayunova_{i}.pdf", key=f"pd_{i}")


last_msg = next((m["content"] for m in reversed(st.session_state.messages) if m["role"] == "assistant" and not m["content"].startswith("Error:")), "")
auto_t = bool(st.session_state.get("speak_now") and voice_on)
st.session_state.speak_now = None

if last_msg and voice_on:
    voice_btn(last_msg, lang, auto_t)
    speak_mp3(last_msg, lang)

audio_in = st.audio_input("🎤 Speak")
t_in = st.chat_input("Ask, draw image, Gmail, or WhatsApp...")

q = t_in
if audio_in and audio_in.getvalue() != st.session_state.get("last_audio"):
    st.session_state["last_audio"] = audio_in.getvalue()
    try:
        tr = gemini.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=["Transcribe this voice into exact Hindi/English text only:", types.Part.from_bytes(data=audio_in.getvalue(), mime_type="audio/wav")]
        )
        q = tr.text.strip()
    except Exception:
        q = ""

if q:

    st.session_state.messages.append({"role": "user", "content": q})
    with st.chat_message("user"):
        st.markdown(q)

    st.session_state["latest_img_url"] = None
    img_keywords = ["image", "photo", "pic", "draw ", "generate image", "tasveer", "wallpaper", "sketch"]

    if any(k in q.lower() for k in img_keywords):
        with st.chat_message("assistant"):
            with st.spinner("🎨 Creating image..."):
                ans = generate_ai_image(q)
                msg = {"role": "assistant", "content": ans}
                if st.session_state.get("latest_img_url"):
                    msg["img_url"] = st.session_state["latest_img_url"]
                    st.session_state["latest_img_url"] = None
                st.session_state.messages.append(msg)
                st.session_state.speak_now = ans
                st.rerun()
    else:
        hist = "\n".join(f"{x['role']}: {x['content'][:400]}" for x in st.session_state.messages[-4:-1])
        with st.chat_message("assistant"):
            with st.spinner("⚡ Processing..."):
                ans = ""
                tools = [research_india, generate_ai_image, draft_gmail, send_whatsapp, device_control]
                for mod in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
                    try:
                        res = gemini.models.generate_content(
                            model=mod,
                            contents=f"Lang:{lang}\nHistory:{hist}\nQuery:{q}",
                            config=types.GenerateContentConfig(system_instruction=PROMPT, tools=tools, temperature=0.1)
                        )
                        if res.text:
                            ans = res.text
                            break
                    except Exception as e:
                        ans = f"Error: {e}"
                msg = {"role": "assistant", "content": ans}
                if st.session_state.get("latest_img_url"):
                    msg["img_url"] = st.session_state["latest_img_url"]
                    st.session_state["latest_img_url"] = None
                st.session_state.messages.append(msg)
                if not ans.startswith("Error:"):
                    st.session_state.speak_now = ans
                st.rerun()
