# Ziada za Studio ya Podcast: rasimu, sampuli ya sauti, violezo, hati kwa mada, maelezo ya kuchapisha, jalada
import io, json, re, textwrap, time
import streamlit as st

_HIFADHIKA = re.compile(r"^(muktadha|muktadha_wangu|lugha$|pumziko$|hati$|idadi|wageni|wenyeji|n_wa|jina_|jinsia_|umri_|nafasi_|cheo_|sauti_|kasi_|mtindo_|hisia_|lahaja_|muziki$|mahadhi$)")


def _barua():
    if st.session_state.get("premium_user"):
        return "premium:" + st.session_state["premium_user"]
    try:
        return st.user.email if st.user.is_logged_in else None
    except Exception:
        return None


def _db():
    import database, db_conn
    c = db_conn.connect(database.db_file)
    c.execute("CREATE TABLE IF NOT EXISTS podcast_rasimu (barua TEXT PRIMARY KEY, data TEXT, saa DOUBLE PRECISION)")
    return c


def _soma(barua):
    c = _db()
    try:
        r = c.execute("SELECT data FROM podcast_rasimu WHERE barua = ?", (barua,)).fetchone()
        c.commit()
        return json.loads(r[0]) if r else None
    finally:
        c.close()


def rasimu(uf):
    """Iite kabla ya widget yoyote ya studio."""
    b = _barua()
    if not b:
        st.caption("💾 Ingia kwenye akaunti ili kuhifadhi rasimu.")
        return

    def hifadhi():
        d = {x[len(uf) + 1:]: v for x, v in st.session_state.items()
             if x.startswith(uf + "_") and _HIFADHIKA.match(x[len(uf) + 1:]) and isinstance(v, (str, int, float, bool))}
        try:
            c = _db()
            c.execute("INSERT INTO podcast_rasimu (barua, data, saa) VALUES (?, ?, ?) ON CONFLICT (barua) "
                      "DO UPDATE SET data = excluded.data, saa = excluded.saa", (b, json.dumps(d), time.time()))
            c.commit(); c.close()
            st.toast("Rasimu imehifadhiwa ✅")
        except Exception:
            st.toast("Rasimu haikuhifadhiwa; jaribu tena.")

    def rejesha():
        try:
            d = _soma(b)
            for x, v in (d or {}).items():
                st.session_state[f"{uf}_{x}"] = v
            st.toast("Rasimu imerejeshwa" if d else "Hakuna rasimu iliyohifadhiwa")
        except Exception:
            st.toast("Rasimu haikusomeka.")

    a, c = st.columns(2)
    a.button("💾 Hifadhi rasimu", key=f"{uf}_r_hifadhi", on_click=hifadhi)
    c.button("📂 Rejesha rasimu", key=f"{uf}_r_rejesha", on_click=rejesha)


def sampuli(ubongo, uf, i, lugha, lahaja, sauti, kasi, mtindo):
    akiba = st.session_state.setdefault(f"{uf}_sampuli", {})
    ufunguo = (lugha, lahaja, sauti, kasi, mtindo)
    if st.button("🔊 Sikiliza sampuli", key=f"{uf}_s_{i}") and ufunguo not in akiba:
        if len(akiba) >= 10:
            st.warning("Umefikia kikomo cha sampuli 10.")
        else:
            maneno = "Hello, this is how my voice sounds." if lugha == "English" else "Habari, hivi ndivyo sauti yangu inavyosikika."
            wav = ubongo.zindua_jifunze_lugha_audio(maneno, lugha, lahaja, sauti, kasi, mtindo)
            if wav:
                akiba[ufunguo] = wav
            else:
                st.warning("Sampuli haikupatikana; jaribu tena.")
    if ufunguo in akiba:
        st.audio(akiba[ufunguo], format="audio/wav")


VIOLEZO = {
    "Mahojiano": ["Karibu kwenye kipindi chetu. Leo tunazungumzia [mada].", "Asante kwa kunikaribisha.", "Tueleze, ulianzaje?"],
    "Elimu ya afya": ["Leo tunajifunza kuhusu [ugonjwa au mada]. Ni nini hasa?", "Kwa lugha rahisi, ni [maelezo].",
                      "Msikilizaji achukue hatua gani?", "Aende kituo cha afya kwa uchunguzi na ushauri."],
    "Habari": ["Hizi ni habari za leo.", "Habari ya kwanza: [tukio, mahali, tarehe]."],
    "Mahubiri": ["Karibuni. Somo letu leo ni [kichwa].", "Tusome [kitabu na aya]."],
}


def _weka_hati(uf, majina, mistari):
    st.session_state[f"{uf}_hati"] = "\n".join(f"{majina[n % len(majina)]}: {m}" for n, m in enumerate(mistari))


def _json(ubongo, mfumo, ujumbe):
    t = ubongo.piga_json(mfumo, ujumbe)
    return json.loads(t[t.index("{"): t.rindex("}") + 1])


def kabla_ya_hati(ubongo, uf, lugha, majina):
    if not majina:
        return
    with st.expander("✨ Anza haraka: kiolezo au mada"):
        ipo = bool(st.session_state.get(f"{uf}_hati", "").strip())
        ruhusa = not ipo or st.checkbox("Badilisha hati iliyopo", key=f"{uf}_badili")
        aina = st.selectbox("Kiolezo", list(VIOLEZO), key=f"{uf}_kiolezo")
        st.button("Tumia kiolezo", key=f"{uf}_tumia", disabled=not ruhusa,
                  on_click=_weka_hati, args=(uf, majina, VIOLEZO[aina]))
        mada = st.text_input("Au andika mada", key=f"{uf}_mada", max_chars=200)

        def andika():
            n = st.session_state.get(f"{uf}_n_ai", 0)
            if n >= 5:
                st.toast("Umefikia kikomo cha rasimu 5.")
                return
            try:
                j = _json(ubongo, f"Write a short podcast script (at most 12 lines) in {lugha}. Speakers: {', '.join(majina)}. "
                          "Do not invent statistics or quotes. For health topics end by advising a health professional. "
                          'Return JSON {"mistari": ["Name: words", ...]} using only those names.', mada)
                st.session_state[f"{uf}_hati"] = "\n".join(str(x) for x in j["mistari"])
                st.session_state[f"{uf}_n_ai"] = n + 1
            except Exception:
                st.toast("Rasimu haikuandikwa; jaribu tena.")

        st.button("Niandikie rasimu", key=f"{uf}_andika", disabled=not (ruhusa and mada.strip()), on_click=andika)
        st.caption("Hakiki rasimu ya AI kabla ya kuichapisha, hasa taarifa za afya.")


def _jalada(kichwa, majina):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1080, 1080), "#14213d")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1080, 24), fill="#fca311")
    d.text((80, 100), "PODCAST", font=ImageFont.load_default(44), fill="#fca311")
    y = 260
    for m in textwrap.wrap(kichwa, 22)[:6]:
        d.text((80, y), m, font=ImageFont.load_default(72), fill="white")
        y += 96
    for n, m in enumerate(textwrap.wrap(", ".join(majina), 40)[:3]):
        d.text((80, 900 + n * 50), m, font=ImageFont.load_default(38), fill="#e5e5e5")
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def kuchapisha(ubongo, uf, lugha, majina):
    hati = st.session_state.get(f"{uf}_hati", "").strip()
    if not hati:
        return
    with st.expander("📣 Kichwa, maelezo na picha ya jalada"):
        if st.button("Pendekeza kichwa na maelezo", key=f"{uf}_chapisha"):
            try:
                j = _json(ubongo, f"From this podcast script write, in {lugha}, a title (max 60 characters) and a short social media "
                          "description with 3 hashtags. Add no claims that are not in the script. For health content say it is "
                          'educational, not medical advice. Return JSON {"kichwa": "", "maelezo": ""}.', hati[:6000])
                st.session_state[f"{uf}_kichwa"] = str(j["kichwa"])
                st.session_state[f"{uf}_maelezo_ch"] = str(j["maelezo"])
            except Exception:
                st.warning("Imeshindikana; jaribu tena.")
        kichwa = st.text_input("Kichwa cha podcast", key=f"{uf}_kichwa", max_chars=80)
        st.text_area("Maelezo ya kuchapisha", key=f"{uf}_maelezo_ch")
        if kichwa.strip():
            picha = _jalada(kichwa.strip(), majina)
            st.image(picha, width=300)
            st.download_button("⬇️ Pakua jalada", picha, "jalada.png", "image/png", key=f"{uf}_jalada")
