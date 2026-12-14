import datetime as dt

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Clima", page_icon="⛅", layout="wide")

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

CODIGOS = {
    0: ("Céu limpo", "☀️"), 1: ("Predominantemente limpo", "🌤️"), 2: ("Parcialmente nublado", "⛅"),
    3: ("Nublado", "☁️"), 45: ("Neblina", "🌫️"), 48: ("Neblina com geada", "🌫️"),
    51: ("Garoa fraca", "🌦️"), 53: ("Garoa moderada", "🌦️"), 55: ("Garoa intensa", "🌧️"),
    56: ("Garoa congelante", "🌧️"), 57: ("Garoa congelante", "🌧️"),
    61: ("Chuva fraca", "🌦️"), 63: ("Chuva moderada", "🌧️"), 65: ("Chuva forte", "🌧️"),
    66: ("Chuva congelante", "🌧️"), 67: ("Chuva congelante", "🌧️"),
    71: ("Neve fraca", "🌨️"), 73: ("Neve moderada", "🌨️"), 75: ("Neve forte", "❄️"), 77: ("Grãos de neve", "❄️"),
    80: ("Pancadas fracas", "🌦️"), 81: ("Pancadas moderadas", "🌧️"), 82: ("Pancadas violentas", "⛈️"),
    85: ("Pancadas de neve", "🌨️"), 86: ("Pancadas de neve fortes", "❄️"),
    95: ("Trovoada", "⛈️"), 96: ("Trovoada com granizo", "⛈️"), 99: ("Trovoada com granizo forte", "⛈️"),
}

# Cores do cartão principal por condição (claro, escuro)
TEMAS = {
    "sol": ("#2a7de1", "#63c3ff"), "noite": ("#121634", "#2b2f6e"), "nublado": ("#2a3546", "#5f7898"),
    "chuva": ("#17263c", "#3f6a96"), "tempestade": ("#171229", "#4a3a7a"),
    "neve": ("#243650", "#6f93b5"), "neblina": ("#2d343d", "#63707e"),
}


def tema_do_codigo(cod, dia):
    if cod in (0, 1, 2):
        return "sol" if dia else "noite"
    if cod == 3:
        return "nublado"
    if cod in (45, 48):
        return "neblina"
    if cod in (71, 73, 75, 77, 85, 86):
        return "neve"
    if cod in (95, 96, 99):
        return "tempestade"
    return "chuva"


def nivel_uv(uv):
    if uv is None:
        return "—"
    return "Baixo" if uv < 3 else "Moderado" if uv < 6 else "Alto" if uv < 8 else "Muito alto" if uv < 11 else "Extremo"


def nivel_aqi(aqi):
    if aqi is None:
        return "—"
    for lim, nome in [(50, "Boa"), (100, "Moderada"), (150, "Ruim para sensíveis"), (200, "Ruim"), (300, "Muito ruim")]:
        if aqi <= lim:
            return nome
    return "Perigosa"


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_cidades(nome):
    r = requests.get(GEO_URL, params={"name": nome, "count": 8, "language": "pt", "format": "json"}, timeout=15)
    r.raise_for_status()
    return [
        {
            "rotulo": ", ".join(x for x in [c["name"], c.get("admin1"), c.get("country")] if x),
            "lat": c["latitude"],
            "lon": c["longitude"],
        }
        for c in r.json().get("results", [])
    ]


@st.cache_data(ttl=900, show_spinner=False)
def buscar_clima(lat, lon, unidade, dias):
    f = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "temperature_unit": unidade, "wind_speed_unit": "kmh",
            "forecast_days": dias, "forecast_hours": 48,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_gusts_10m",
            "hourly": "temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_gusts_10m,uv_index,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max",
        },
        timeout=20,
    )
    f.raise_for_status()
    try:
        a = requests.get(
            AIR_URL,
            params={"latitude": lat, "longitude": lon, "timezone": "auto",
                    "current": "us_aqi,pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone"},
            timeout=20,
        )
        a.raise_for_status()
        ar = a.json().get("current")
    except Exception:
        ar = None
    return f.json(), ar, dt.datetime.now()


def gerar_alertas(atual, horas, diario, ar):
    # A Open-Meteo não envia alertas oficiais; estes são calculados pela previsão.
    al = []
    prox = horas.head(24)
    rajada = max(atual["wind_gusts_10m"] or 0, prox["wind_gusts_10m"].max())
    chuva_h = prox["precipitation"].max()
    prob = prox["precipitation_probability"].max()
    sens_max = max(atual["apparent_temperature"], prox["apparent_temperature"].max())
    sens_min = min(atual["apparent_temperature"], prox["apparent_temperature"].min())
    uv = diario["uv_index_max"].iloc[0]
    if prox["weather_code"].isin([95, 96, 99]).any():
        al.append(("erro", "Risco de trovoadas", "Há previsão de trovoadas nas próximas 24 h. Evite áreas abertas."))
    if chuva_h >= 20:
        al.append(("erro", "Chuva muito forte", f"Até {chuva_h:.1f} mm em uma hora. Risco de alagamentos."))
    elif chuva_h >= 7.5 or prob >= 80:
        al.append(("aviso", "Chuva provável", f"Probabilidade de até {prob:.0f}% e até {chuva_h:.1f} mm/h."))
    if rajada >= 70:
        al.append(("erro", "Ventos muito fortes", f"Rajadas de até {rajada:.0f} km/h."))
    elif rajada >= 50:
        al.append(("aviso", "Rajadas de vento", f"Rajadas de até {rajada:.0f} km/h."))
    if sens_max >= 40:
        al.append(("erro", "Calor extremo", f"Sensação térmica de até {sens_max:.0f}°. Hidrate-se e evite o sol forte."))
    elif sens_max >= 35:
        al.append(("aviso", "Calor intenso", f"Sensação térmica de até {sens_max:.0f}°."))
    if sens_min <= -10:
        al.append(("erro", "Frio extremo", f"Sensação térmica de até {sens_min:.0f}°."))
    elif sens_min <= 3:
        al.append(("aviso", "Frio intenso", f"Sensação térmica de até {sens_min:.0f}°."))
    if uv is not None and uv >= 11:
        al.append(("erro", "Índice UV extremo", f"UV máximo de {uv:.1f} hoje. Evite exposição ao sol."))
    elif uv is not None and uv >= 8:
        al.append(("aviso", "Índice UV muito alto", f"UV máximo de {uv:.1f} hoje. Use protetor solar."))
    if ar and ar.get("us_aqi") is not None:
        if ar["us_aqi"] > 150:
            al.append(("erro", "Qualidade do ar ruim", f"AQI {ar['us_aqi']:.0f}. Evite atividade física ao ar livre."))
        elif ar["us_aqi"] > 100:
            al.append(("aviso", "Ar ruim para grupos sensíveis", f"AQI {ar['us_aqi']:.0f}."))
    return al


# ---------------- Barra lateral ----------------
with st.sidebar:
    st.title("⛅ Clima")
    busca = st.text_input("Cidade", value=st.session_state.get("busca", "Fortaleza"))
    st.session_state["busca"] = busca
    try:
        opcoes = buscar_cidades(busca) if busca.strip() else []
    except Exception as e:
        opcoes = []
        st.error(f"Erro ao buscar cidade: {e}")
    if not opcoes:
        st.warning("Nenhuma cidade encontrada.")
        st.stop()
    escolha = st.selectbox("Resultado", opcoes, format_func=lambda c: c["rotulo"])
    unidade = st.radio("Temperatura", ["celsius", "fahrenheit"], format_func=lambda u: "°C" if u == "celsius" else "°F", horizontal=True)
    dias = st.radio("Previsão diária", [7, 15], format_func=lambda d: f"{d} dias", horizontal=True)
    if st.button("🔄 Atualizar agora", width='stretch'):
        st.cache_data.clear()
        st.rerun()
    st.caption("Atualiza sozinho a cada 15 minutos. Para trocar entre modo claro e escuro, use o menu ⋮ → Settings → Theme.")
    st.caption("Dados: Open-Meteo. Os alertas são calculados pela previsão e não substituem Defesa Civil/INMET.")

U = "°C" if unidade == "celsius" else "°F"


@st.fragment(run_every="15m")
def painel():
    try:
        f, ar, quando = buscar_clima(escolha["lat"], escolha["lon"], unidade, dias)
    except Exception as e:
        st.error(f"Não foi possível obter o clima. Verifique a internet. ({e})")
        return

    c = f["current"]
    horas = pd.DataFrame(f["hourly"])
    horas["time"] = pd.to_datetime(horas["time"])
    diario = pd.DataFrame(f["daily"])
    diario["time"] = pd.to_datetime(diario["time"])
    agora = pd.to_datetime(c["time"]).floor("h")
    horas = horas[horas["time"] >= agora].reset_index(drop=True)
    h0 = horas.iloc[0]
    d0 = diario.iloc[0]
    desc, icone = CODIGOS.get(c["weather_code"], ("—", "❔"))
    a, b = TEMAS[tema_do_codigo(c["weather_code"], c["is_day"] == 1)]

    # Cartão principal com cor que muda conforme o tempo
    st.markdown(
        f"""
        <div style="background:linear-gradient(135deg,{a},{b});border-radius:20px;padding:24px 32px;color:#fff;
                    display:flex;align-items:center;gap:28px;flex-wrap:wrap;">
          <div style="font-size:84px;line-height:1">{icone}</div>
          <div>
            <div style="font-size:14px;opacity:.9">📍 {escolha['rotulo']}</div>
            <div style="font-size:64px;font-weight:300;line-height:1.05">{c['temperature_2m']:.0f}{U}</div>
            <div style="font-size:20px">{desc}</div>
            <div style="font-size:14px;opacity:.9">Sensação {c['apparent_temperature']:.0f}{U} · Máx {d0['temperature_2m_max']:.0f}{U} · Mín {d0['temperature_2m_min']:.0f}{U}</div>
          </div>
          <div style="margin-left:auto;font-size:14px;opacity:.95;line-height:1.8">
            🌅 Nascer do sol: <b>{d0['sunrise'][11:16]}</b><br>🌇 Pôr do sol: <b>{d0['sunset'][11:16]}</b><br>
            ☔ Chuva hoje: <b>{d0['precipitation_probability_max']:.0f}%</b>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(f"Atualizado às {quando:%H:%M} · próxima atualização automática em até 15 min · fuso {f['timezone']}")

    alertas = gerar_alertas(c, horas, diario, ar)
    t_geral, t_horas, t_dias, t_ar, t_alertas = st.tabs(
        ["🏠 Visão geral", "🕐 Por hora", f"📅 {dias} dias", "🍃 Ar & UV", f"⚠️ Alertas ({len(alertas)})"]
    )

    with t_geral:
        if alertas:
            nivel, titulo, det = alertas[0]
            (st.error if nivel == "erro" else st.warning)(f"**{titulo}** — {det}" + (f"  (+{len(alertas) - 1} alertas)" if len(alertas) > 1 else ""))
        else:
            st.success("Sem alertas para as próximas 24 horas.")
        uv_agora = float(h0["uv_index"] or 0)
        m = st.columns(4)
        m[0].metric("💧 Umidade do ar", f"{c['relative_humidity_2m']:.0f}%")
        m[1].metric("☔ Chance de chuva", f"{h0['precipitation_probability']:.0f}%", f"{d0['precipitation_sum']:.1f} mm hoje", delta_color="off")
        m[2].metric("🕶️ Índice UV", f"{uv_agora:.1f}", nivel_uv(uv_agora), delta_color="off")
        m[3].metric("🌡️ Sensação térmica", f"{c['apparent_temperature']:.0f}{U}")
        m = st.columns(4)
        m[0].metric("💨 Vento", f"{c['wind_speed_10m']:.0f} km/h", f"rajadas {c['wind_gusts_10m']:.0f}", delta_color="off")
        m[1].metric("🧭 Pressão", f"{c['pressure_msl']:.0f} hPa")
        m[2].metric("☁️ Nuvens", f"{c['cloud_cover']:.0f}%")
        aqi = ar.get("us_aqi") if ar else None
        m[3].metric("🍃 Qualidade do ar", "—" if aqi is None else f"AQI {aqi:.0f}", nivel_aqi(aqi), delta_color="off")

        st.subheader("Próximas horas")
        cols = st.columns(8)
        for i, col in enumerate(cols):
            if i >= len(horas):
                break
            h = horas.iloc[i]
            ic = CODIGOS.get(int(h["weather_code"]), ("", "❔"))[1]
            rotulo = "Agora" if i == 0 else h["time"].strftime("%H:%M")
            col.markdown(
                f"<div style='text-align:center'><small>{rotulo}</small>"
                f"<div style='font-size:30px'>{ic}</div><b>{h['temperature_2m']:.0f}{U}</b>"
                f"<br><small>☔ {h['precipitation_probability']:.0f}%</small></div>",
                unsafe_allow_html=True,
            )

    with t_horas:
        st.subheader("Temperatura nas próximas 48 horas")
        graf = horas.set_index("time")[["temperature_2m", "apparent_temperature"]]
        graf.columns = [f"Temperatura ({U})", f"Sensação ({U})"]
        st.line_chart(graf)
        st.subheader("Probabilidade de chuva (%)")
        st.bar_chart(horas.set_index("time")[["precipitation_probability"]].rename(columns={"precipitation_probability": "Chuva (%)"}))
        tabela = pd.DataFrame({
            "Hora": horas["time"].dt.strftime("%d/%m %H:%M"),
            "Tempo": [CODIGOS.get(int(x), ("", "❔"))[1] + " " + CODIGOS.get(int(x), ("—", ""))[0] for x in horas["weather_code"]],
            f"Temp ({U})": horas["temperature_2m"].round(0),
            f"Sensação ({U})": horas["apparent_temperature"].round(0),
            "Chuva (%)": horas["precipitation_probability"],
            "Chuva (mm)": horas["precipitation"],
            "UV": horas["uv_index"].round(1),
        })
        st.dataframe(tabela, hide_index=True, width='stretch')

    with t_dias:
        st.subheader(f"Previsão para {dias} dias")
        nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        tabela = pd.DataFrame({
            "Dia": [("Hoje" if i == 0 else nomes[d.weekday()]) + d.strftime(" %d/%m") for i, d in enumerate(diario["time"])],
            "Tempo": [CODIGOS.get(int(x), ("", "❔"))[1] + " " + CODIGOS.get(int(x), ("—", ""))[0] for x in diario["weather_code"]],
            f"Mín ({U})": diario["temperature_2m_min"].round(0),
            f"Máx ({U})": diario["temperature_2m_max"].round(0),
            "Chuva (%)": diario["precipitation_probability_max"],
            "Chuva (mm)": diario["precipitation_sum"],
            "UV máx": diario["uv_index_max"].round(1),
            "Rajada (km/h)": diario["wind_gusts_10m_max"].round(0),
        })
        st.dataframe(tabela, hide_index=True, width='stretch')
        st.line_chart(diario.set_index("time")[["temperature_2m_max", "temperature_2m_min"]].rename(
            columns={"temperature_2m_max": f"Máxima ({U})", "temperature_2m_min": f"Mínima ({U})"}))

    with t_ar:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Qualidade do ar")
            if not ar or ar.get("us_aqi") is None:
                st.info("Sem dados de qualidade do ar para este local.")
            else:
                st.metric("AQI (padrão EUA)", f"{ar['us_aqi']:.0f}", nivel_aqi(ar["us_aqi"]), delta_color="off")
                st.progress(min(1.0, ar["us_aqi"] / 300))
                st.dataframe(pd.DataFrame({
                    "Poluente": ["PM2.5", "PM10", "Ozônio (O₃)", "NO₂", "SO₂", "CO"],
                    "µg/m³": [ar.get("pm2_5"), ar.get("pm10"), ar.get("ozone"), ar.get("nitrogen_dioxide"), ar.get("sulphur_dioxide"), ar.get("carbon_monoxide")],
                }), hide_index=True, width='stretch')
        with col2:
            st.subheader("Índice UV")
            st.metric("UV agora", f"{uv_agora:.1f}", nivel_uv(uv_agora), delta_color="off")
            st.metric("UV máximo hoje", f"{d0['uv_index_max']:.1f}", nivel_uv(d0["uv_index_max"]), delta_color="off")
            ref = max(uv_agora, d0["uv_index_max"] or 0)
            st.info("Sem necessidade de proteção especial." if ref < 3 else
                    "Use óculos de sol e protetor solar." if ref < 6 else
                    "Proteção necessária: protetor FPS 30+, chapéu e sombra entre 10h e 16h." if ref < 8 else
                    "Proteção extra: evite o sol entre 10h e 16h." if ref < 11 else
                    "Evite exposição ao sol.")
            st.bar_chart(horas.set_index("time")[["uv_index"]].rename(columns={"uv_index": "UV por hora"}))

    with t_alertas:
        if not alertas:
            st.success("Nenhuma condição de risco identificada para as próximas 24 horas.")
        for nivel, titulo, det in alertas:
            (st.error if nivel == "erro" else st.warning)(f"**{titulo}**\n\n{det}")


painel()
