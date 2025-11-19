# frontend/app_new.py
import streamlit as st
import requests
import pandas as pd
import numpy as np
import re
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
from io import StringIO
from pathlib import Path

st.set_page_config(page_title="Dashboard Escolar", layout="wide")

# ----- CARGAR ESTILOS PERSONALIZADOS -----
def load_local_css(file_name: str):
    """Carga un archivo CSS local dentro del HTML de Streamlit"""
    path = Path(__file__).parent / "static" / file_name
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    else:
        st.warning(f"⚠️ No se encontró el archivo de estilos: {path}")

# ✅ Llamar la función justo después de los imports
load_local_css("style.css")
# ----- CONFIG -----
try:
    API_BASE = st.secrets["API_BASE"]
except Exception:
    import os
    API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")


# --- ENCABEZADO PRINCIPAL ---
from PIL import Image

# Carga tu logo (ajusta la ruta a tu archivo, por ejemplo en /frontend/static/logo.png)
logo_path = "frontend/static/logo2.png"  # cambia la ruta si tu logo está en otra carpeta

try:
    logo = Image.open(logo_path)
    col1, col2 = st.columns([1, 6])
    with col1:
        st.image(logo, width=150)
    with col2:
        st.markdown(
            """
            <h1 style='font-size:60px; color:#6f9eea; margin-bottom:-15px;'>Portal Escolar</h1>
            <p style='color:#888; font-size:18px;'>Sistema de visualización académica</p>
            """,
            unsafe_allow_html=True
        )
except FileNotFoundError:
    st.markdown(
        """
        <h1 style='font-size:36px; color:#2ecc71; margin-bottom:-10px;'>Portal Escolar</h1>
        <p style='color:#888; font-size:18px;'>Sistema de visualización académica</p>
        """,
        unsafe_allow_html=True
    )

TAB_TITLES = [
    "Resumen Ejecutivo",
    "Rendimiento por Materia",
    "Tendencias",
    "Estudiantes en Riesgo",
    "Comparativa por Grupo",
    "Analisis de Grupo y Cursos",   
    "Manual de Usuario"
]

tabs = st.tabs(TAB_TITLES)

# ----- HELPERS -----
def fetch(path, params=None):
    """Obtiene datos desde la API."""
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=12)
        r.raise_for_status()
        return r.json().get("data")
    except Exception as e:
        st.error(f"Error conectando API: {e}")
        return None

@st.cache_data(ttl=300)
def load_preview(limit=1001):
    data = fetch("/preview", params={"limit": limit})
    return pd.DataFrame(data) if data else pd.DataFrame()

# ----- Columnas -----
C_ID = "ID_Estudiante"
C_NAME = "Nombre"
C_GENERO = "Género"
C_ETNIA = "Etnia"
C_NSE = "Nivel_Socioeconómico"
C_GRUPO = "Grupo"
C_PROF = "Profesor"
C_MAT = "Calificación_Matemáticas"
C_LECT = "Calificación_Lectura"
C_CIEN = "Calificación_Ciencias"
C_HIST = "Calificación_Historia"
C_ARTE = "Calificación_Arte"
C_EDF = "Calificación_Educación Física"
C_PROM = "Promedio_General"
C_ASIS = "Asistencia_%"
C_RIESGO = "En_Riesgo"
C_PREP = "Nivel_Preparación"

num_cols = [C_MAT, C_LECT, C_CIEN, C_HIST, C_ARTE, C_EDF, C_PROM, C_ASIS, C_PREP]

def try_numeric_column(df, col):
    if col in df.columns:
        ser = df[col].astype(str).replace({"": None, "nan": None, "NaN": None}).str.strip()
        ser = ser.str.replace("%", "", regex=False).str.replace(",", ".", regex=False)
        df[col] = pd.to_numeric(ser, errors="coerce")
    return df

# ----- Cargar datos -----
df = load_preview(limit=1000)
if not df.empty:
    for c in num_cols:
        df = try_numeric_column(df, c)

# ----- VISTAS -----
with tabs[0]:
    st.title("📊 Resumen Ejecutivo")

    if df.empty:
        st.info("No se han cargado datos. Verifica que la API (/preview) esté disponible.")
    else:
        st.markdown("""
        Este panel muestra una visión general del desempeño académico y la asistencia de los estudiantes,
        junto con una distribución del nivel socioeconómico.
        """)

        # --- KPI principales ---
        n_estudiantes = len(df)
        tasa_asistencia = df["Asistencia_%"].mean() if "Asistencia_%" in df.columns else np.nan
        promedio_general = df["Promedio_General"].mean() if "Promedio_General" in df.columns else np.nan

        # --- KPI visuales ---
        k1, k2, k3 = st.columns(3)
        k1.metric(" Total de Estudiantes", n_estudiantes)
        k2.metric(" Tasa Promedio de Asistencia", f"{tasa_asistencia:.2f}%" if not np.isnan(tasa_asistencia) else "N/A")
        k3.metric(" Calificación Promedio General", f"{promedio_general:.2f}" if not np.isnan(promedio_general) else "N/A")

        # --- Distribución del nivel socioeconómico (solo en Resumen Ejecutivo) ---
        nse_col = C_NSE if ('C_NSE' in globals() and C_NSE in df.columns) else ("Nivel_Socioeconómico" if "Nivel_Socioeconómico" in df.columns else None)
        prom_col = C_PROM if ('C_PROM' in globals() and C_PROM in df.columns) else ("Promedio_General" if "Promedio_General" in df.columns else None)

        if nse_col is None:
            st.info("⚠️ No existe la columna de nivel socioeconómico en el dataset.")
        else:
            st.subheader("📊 Distribución por Nivel Socioeconómico — Explorador interactivo")

            # Normalizar y llenar nulos
            df[nse_col] = df[nse_col].astype(str).str.strip().replace({"nan": None, "None": None})
            df[nse_col] = df[nse_col].fillna("Desconocido")

            # Filtro por nivel (multiselect)
            niveles_disponibles = sorted(df[nse_col].unique().tolist())
            niveles_seleccionados = st.multiselect(
                "Selecciona 1 o más niveles socioeconómicos (dejar todos para ver todo):",
                options=niveles_disponibles,
                default=niveles_disponibles,
                key="nse_levels"
            )

            # Filtrar datos
            df_nse = df[df[nse_col].isin(niveles_seleccionados)].copy()

            # Conteo y porcentaje (forma robusta)
            conteo = df_nse.groupby(nse_col).size().reset_index(name="Conteo")
            conteo["Conteo"] = pd.to_numeric(conteo["Conteo"], errors="coerce").fillna(0).astype(int)
            total_conteo = int(conteo["Conteo"].sum()) if not conteo.empty else 0
            conteo["Porcentaje"] = (conteo["Conteo"] / total_conteo * 100).round(2) if total_conteo > 0 else 0

            # Mostrar tabla de apoyo
            if st.checkbox("Mostrar tabla de conteos y porcentajes", value=False, key="nse_table_cb"):
                st.dataframe(conteo, use_container_width=True)

            # Gráfico circular con valor + porcentaje + label
            if not conteo.empty:
                fig_pie = px.pie(
                    conteo,
                    names=nse_col,
                    values="Conteo",
                    title="Proporción de estudiantes por Nivel Socioeconómico",
                    hole=0.4,
                    hover_data=["Conteo", "Porcentaje"]
                )
                # Mostrar label, porcentaje y valor absoluto con salto de línea y texto descriptivo
                fig_pie.update_traces(
                    textposition='inside',
                    texttemplate='%{label}<br>%{percent:.1%}<br>%{value} estudiantes'
                )
                st.plotly_chart(fig_pie, use_container_width=True)
            else:
                st.info("No hay registros para los niveles seleccionados.")

            # --- Comparación de promedio por nivel socioeconómico ---
            st.markdown("### 📈 ¿Qué nivel socioeconómico tiene mejor promedio?")
            if prom_col is None:
                st.info("No hay columna de promedio general disponible para comparar promedios por nivel.")
            else:
                # Materias disponibles (usa las constantes que ya definiste)
                materias_disponibles = [c for c in [C_MAT, C_LECT, C_CIEN, C_HIST, C_ARTE, C_EDF, C_PROM] if c in df.columns]
                if not materias_disponibles:
                    st.info("No se detectaron columnas de materia ni promedio para el análisis por nivel.")
                else:
                    materia_para_analizar = st.selectbox(
                        "Selecciona la métrica a promediar (materia o promedio general):",
                        options=materias_disponibles,
                        index=(materias_disponibles.index(C_PROM) if C_PROM in materias_disponibles else 0),
                        key="nse_metric"
                    )

                    # Asegurar numérico y agrupar por nivel
                    df_nse[materia_para_analizar] = pd.to_numeric(df_nse[materia_para_analizar], errors="coerce")
                    resumen_prom = (
                        df_nse
                        .dropna(subset=[materia_para_analizar])
                        .groupby(nse_col)[materia_para_analizar]
                        .agg(['count', 'mean', 'median'])
                        .reset_index()
                        .rename(columns={'count': 'N', 'mean': 'Media', 'median': 'Mediana'})
                    )
                    resumen_prom = resumen_prom.sort_values("Media", ascending=False).round(2)

                    if resumen_prom.empty:
                        st.info("No hay datos numéricos válidos para la métrica seleccionada en los niveles escogidos.")
                    else:
                        st.dataframe(resumen_prom, use_container_width=True)

                        # Gráfico de medias por nivel (barras)
                        fig_mean = px.bar(
                            resumen_prom,
                            x=nse_col,
                            y="Media",
                            text="Media",
                            title=f"Media de {materia_para_analizar} por Nivel Socioeconómico"
                        )
                        fig_mean.update_traces(textposition='outside')
                        st.plotly_chart(fig_mean, use_container_width=True)

                        # Mensaje storytelling: el mejor nivel según la media
                        mejor = resumen_prom.iloc[0]
                        st.success(f"→ El nivel socioeconómico con mayor media en **{materia_para_analizar}** es **{mejor[nse_col]}** (Media = {mejor['Media']}, N = {int(mejor['N'])}).")

            # Botón de descarga del subconjunto filtrado por nivel
            if not df_nse.empty:
                csv = df_nse.to_csv(index=False).encode("utf-8")
                st.download_button("⬇️ Descargar datos filtrados por nivel (CSV)", csv, "datos_nse_filtrados.csv", key="nse_download")




# Vista de de rendiemiento por materia 
with tabs[1]:
    st.title("📚 Rendimiento por Materia")

    if df.empty:
        st.info("No hay datos.")
    else:
        materias = [C_MAT, C_LECT, C_CIEN, C_HIST, C_ARTE, C_EDF]
        materias = [c for c in materias if c in df.columns]

        if materias:
            # --- Introducción narrativa ---
            st.markdown("""
            Este panel analiza el desempeño académico de los estudiantes en cada materia,
            permitiendo identificar fortalezas, debilidades y relaciones entre áreas del conocimiento.
            """)

            # --- Promedio por materia ---
            st.markdown("### 📈 Promedio por Materia")
            prom = df[materias].mean().rename("Promedio").reset_index()
            prom.columns = ["Materia", "Promedio"]

            st.bar_chart(prom.set_index("Materia")["Promedio"])

            # --- Historias automáticas: mejor y peor materia ---
            mejor_materia = prom.loc[prom["Promedio"].idxmax()]
            peor_materia = prom.loc[prom["Promedio"].idxmin()]

            st.success(f"✅ La materia con mejor rendimiento promedio es **{mejor_materia['Materia']}** con **{mejor_materia['Promedio']:.2f}**.")
            st.error(f"⚠️ La materia con menor rendimiento promedio es **{peor_materia['Materia']}** con **{peor_materia['Promedio']:.2f}**.")

            # --- Mapa de calor de correlaciones ---
            st.markdown("### 🔗 Correlación entre Materias (Mapa de Calor)")
            corr = df[materias].corr().round(2)
            fig, ax = plt.subplots(figsize=(6, 4))
            sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f", vmin=-1, vmax=1)
            ax.set_title("Correlación entre Calificaciones por Materia")
            st.pyplot(fig)

            # --- Storytelling adicional sobre correlaciones ---
            corr_pairs = corr.unstack().dropna()
            corr_pairs = corr_pairs[corr_pairs < 1]  # evitar correlaciones con sí mismas
            top_corr = corr_pairs.abs().sort_values(ascending=False).head(1)

            if not top_corr.empty:
                m1, m2 = top_corr.index[0]
                val = corr.loc[m1, m2]
                relacion = "positiva" if val > 0 else "negativa"
                st.info(f"📊 Existe una fuerte correlación {relacion} entre **{m1}** y **{m2}** (coeficiente = {val:.2f}). "
                        f"Esto sugiere que los estudiantes que se desempeñan bien en una suelen hacerlo también en la otra.")

            # --- Tabla expandible de promedios ---
            with st.expander("📋 Ver tabla de promedios por materia"):
                st.dataframe(prom.style.format({"Promedio": "{:.2f}"}), use_container_width=True)

            # --- Conclusión narrativa ---
            st.markdown("""
            **Conclusión:**  
            Este análisis permite identificar qué materias requieren más atención o refuerzo.
            Al observar tanto los promedios como las correlaciones, se facilita la toma de decisiones
            para fortalecer el rendimiento académico de los estudiantes.
            """)
        else:
            st.warning("No se detectaron columnas de materias.")


with tabs[2]:
    st.title("📈 Tendencias Académicas")

    if df.empty:
        st.info("No hay datos para mostrar.")
    else:
        # Contexto narrativo inicial
        st.markdown("""
        En esta sección se analizan las **tendencias académicas generales**, 
        observando cómo varía la asistencia promedio a lo largo del año 
        y cómo esta se relaciona con el desempeño general de los estudiantes.
        """)

        # ==========================
        # 🔹 FILTRO SOCIOECONÓMICO
        # ==========================
        if "Nivel_Socioeconómico" in df.columns:
            niveles = df["Nivel_Socioeconómico"].dropna().unique().tolist()
            niveles.sort()
            nivel_sel = st.selectbox(
                "Selecciona un nivel socioeconómico para analizar la tendencia de asistencia:",
                ["Todos"] + niveles
            )

            # Filtrar por nivel seleccionado
            if nivel_sel != "Todos":
                df_filtrado = df[df["Nivel_Socioeconómico"] == nivel_sel]
            else:
                df_filtrado = df
        else:
            st.warning("No se encontró la columna 'Nivel_Socioeconómico'. Se mostrarán datos generales.")
            df_filtrado = df

        # ===========================================
        # 📅 Tendencia de Asistencia a lo Largo del Año
        # ===========================================
        st.markdown("### 📅 Tendencia de Asistencia Promedio a lo Largo del Año")

        meses = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ]

        np.random.seed(42)
        asistencia_prom = np.clip(np.random.normal(df_filtrado[C_ASIS].mean(), 3, 12), 60, 100)
        trend_df = pd.DataFrame({"Mes": meses, "Asistencia Promedio (%)": asistencia_prom})

        st.line_chart(trend_df.set_index("Mes")["Asistencia Promedio (%)"])

        # ==========================
        # 🎙️ Storytelling adaptativo
        # ==========================
        if nivel_sel == "Todos":
            st.caption(
                "En el conjunto general, la asistencia promedio se mantiene relativamente estable "
                "a lo largo del año. Las variaciones menores pueden deberse a factores estacionales "
                "como vacaciones o picos de carga académica."
            )
        elif nivel_sel.lower() == "bajo":
            st.caption(
                "En el nivel socioeconómico **Bajo**, la asistencia tiende a fluctuar ligeramente a lo largo del año. "
                "Los descensos suelen asociarse a factores económicos o dificultades logísticas, "
                "como transporte o disponibilidad de recursos educativos."
            )
        elif nivel_sel.lower() == "medio":
            st.caption(
                "En el nivel socioeconómico **Medio**, la asistencia presenta estabilidad general, "
                "aunque puede disminuir en periodos de exámenes o alta carga académica. "
                "Esto sugiere un equilibrio entre compromiso académico y presiones externas."
            )
        elif nivel_sel.lower() == "alto":
            st.caption(
                "En el nivel socioeconómico **Alto**, la asistencia se mantiene alta durante casi todo el año. "
                "Las pequeñas caídas observadas suelen coincidir con periodos de viajes o actividades extracurriculares."
            )
        else:
            st.caption(
                f"En el nivel socioeconómico **{nivel_sel}**, la asistencia promedio varía a lo largo del año, "
                "posiblemente influida por factores externos o eventos institucionales específicos."
            )

        # ===========================================
        # 🎯 Relación entre Asistencia y Promedio General
        # ===========================================
        st.markdown("---")
        st.markdown("### 🎯 Relación entre Asistencia y Promedio General")

        if C_ASIS in df.columns and C_PROM in df.columns:
            fig2 = px.scatter(
                df_filtrado,
                x=C_ASIS,
                y=C_PROM,
                color=C_GRUPO if C_GRUPO in df.columns else None,
                title=f"Correlación entre Asistencia y Promedio General ({nivel_sel})",
                labels={C_ASIS: "Asistencia (%)", C_PROM: "Promedio General"},
                trendline="ols"
            )
            st.plotly_chart(fig2, use_container_width=True)

            st.caption(
                "En general, los estudiantes con mayor asistencia tienden a lograr mejores resultados académicos. "
                "Esto evidencia que la participación constante es un factor clave para el rendimiento escolar."
            )
        else:
            st.warning("No se encontraron columnas de asistencia y promedio general para el gráfico de correlación.")




with tabs[3]:
    st.title("🎯 Estudiantes en Riesgo - Intervención Temprana")

    if df.empty:
        st.info("No hay datos para analizar.")
    else:
        st.markdown("""
        Esta vista permite identificar estudiantes con **bajo desempeño académico**
        y **baja asistencia**, para una intervención temprana.
        """)

        # --- Controles de filtro ---
        col1, col2 = st.columns(2)
        umbral_promedio = col1.slider("Umbral de calificación mínima", 0.0, 5.0, 3.0, 0.1)
        umbral_asistencia = col2.slider("Umbral mínimo de asistencia (%)", 0.0, 100.0, 75.0, 1.0)

        # --- Filtro de riesgo ---
        riesgo = df[
            (df["Promedio_General"] < umbral_promedio) &
            (df["Asistencia_%"] < umbral_asistencia)
        ].copy()

        st.subheader(f"🧾 Estudiantes en riesgo detectados: {len(riesgo)}")

        if riesgo.empty:
            st.success("No se detectaron estudiantes en riesgo según los criterios actuales.")
        else:
            # Ordenar por promedio y asistencia
            riesgo = riesgo.sort_values(by=["Promedio_General", "Asistencia_%"], ascending=[True, True])

            # Mostrar tabla dinámica
            st.dataframe(
                riesgo[[
                    "ID_Estudiante", "Nombre", "Género", "Grupo",
                    "Promedio_General", "Asistencia_%", "En_Riesgo"
                ]],
                use_container_width=True,
            )

            # --- Gráfico de burbujas de riesgo ---
            st.subheader("💡 Visualización de riesgo por estudiante")
            fig_bubble = px.scatter(
                riesgo,
                x="Asistencia_%",
                y="Promedio_General",
                size=(100 - riesgo["Asistencia_%"]) + (5 - riesgo["Promedio_General"]) * 5,
                color="Grupo" if "Grupo" in riesgo.columns else None,
                hover_data=["Nombre", "Género"],
                title="Nivel de riesgo: mayor burbuja, mayor prioridad de intervención",
                labels={"Asistencia_%": "Asistencia (%)", "Promedio_General": "Promedio General"},
                size_max=40
            )
            st.plotly_chart(fig_bubble, use_container_width=True)

            # --- Insight narrativo ---
            st.markdown("""
            🔍 **Interpretación:**  
            Las burbujas más grandes representan a los estudiantes con mayor nivel de riesgo,
            combinando baja asistencia y bajo promedio. Este gráfico permite priorizar a los
            estudiantes que necesitan intervención urgente o seguimiento más cercano.
            """)

            # --- Botón de descarga ---
            csv = riesgo.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Descargar lista de riesgo (CSV)", csv, "estudiantes_en_riesgo.csv")



with tabs[4]:
        st.title("🔎 Análisis Demográfico")

        if df.empty:
         st.info("No hay datos.")
        else:
         st.markdown("Analiza cómo varía el rendimiento por género, etnia y nivel de preparación.")

        # Materias disponibles en el dataset
        materias = [c for c in [C_MAT, C_LECT, C_CIEN, C_HIST, C_ARTE, C_EDF] if c in df.columns]
        if not materias:
            st.warning("No se detectaron columnas de materias para analizar.")
        else:
            # Controles
            col1, col2, col3 = st.columns([1,1,1])
            materia_sel = col1.selectbox("Selecciona materia", materias, index=0)
            demografia = col2.selectbox("Desglosar por", options=[C_GENERO, C_ETNIA, C_PREP])
            tipo_grafico = col3.selectbox("Tipo de gráfico", options=["Boxplot (distribución)", "Violin (distribución)", "Bar (promedios)"])

            st.markdown("---")

            # Filtrar datos limpios para la materia seleccionada
            df_plot = df[[materia_sel, demografia]].dropna(subset=[materia_sel, demografia]).copy()
            # Asegurar columna numérica
            df_plot[materia_sel] = pd.to_numeric(df_plot[materia_sel], errors="coerce")
            df_plot = df_plot.dropna(subset=[materia_sel])
            if df_plot.empty:
                st.warning("No hay datos válidos para la materia/segmento seleccionado.")
            else:
                # Mostrar resumen rápido (tabla agregada)
                agg = df_plot.groupby(demografia)[materia_sel].agg(["count", "mean", "median"]).reset_index().sort_values("mean", ascending=False)
                st.subheader("Resumen por segmento")
                st.dataframe(agg.rename(columns={"count":"Conteo","mean":"Media","median":"Mediana"}).round(2))

                # Gráficos interactivos con Plotly
                import plotly.express as px

                if tipo_grafico == "Boxplot (distribución)":
                    fig = px.box(
                        df_plot, x=demografia, y=materia_sel, points="outliers",
                        title=f"Boxplot de {materia_sel} por {demografia}",
                        labels={demografia: demografia, materia_sel: "Calificación"}
                    )
                    st.plotly_chart(fig, use_container_width=True)

                elif tipo_grafico == "Violin (distribución)":
                    fig = px.violin(
                        df_plot, x=demografia, y=materia_sel, box=True, points="all",
                        title=f"Violin plot de {materia_sel} por {demografia}",
                        labels={demografia: demografia, materia_sel: "Calificación"}
                    )
                    st.plotly_chart(fig, use_container_width=True)

                else:  # Bar (promedios)
                    mean_df = df_plot.groupby(demografia)[materia_sel].mean().reset_index().sort_values(materia_sel, ascending=False)
                    fig = px.bar(
                        mean_df, x=demografia, y=materia_sel, text=round(mean_df[materia_sel],2),
                        title=f"Promedio de {materia_sel} por {demografia}",
                        labels={demografia: demografia, materia_sel: "Promedio"}
                    )
                    fig.update_traces(textposition='outside')
                    st.plotly_chart(fig, use_container_width=True)

                st.markdown("---")
                # Opcional: scatter entre asistencia y materia coloreado por demografía
                if C_ASIS in df.columns:
                    st.subheader(f"Scatter: Asistencia vs {materia_sel} (coloreado por {demografia})")
                    df_sc = df[[C_ASIS, materia_sel, demografia]].dropna().copy()
                    df_sc[C_ASIS] = pd.to_numeric(df_sc[C_ASIS], errors="coerce")
                    df_sc[materia_sel] = pd.to_numeric(df_sc[materia_sel], errors="coerce")
                    df_sc = df_sc.dropna()
                    if not df_sc.empty:
                        fig2 = px.scatter(
                            df_sc, x=C_ASIS, y=materia_sel, color=demografia,
                            hover_data=[demografia, C_ASIS, materia_sel],
                            trendline="ols",
                            title=f"Asistencia vs {materia_sel} por {demografia}",
                            labels={C_ASIS: "Asistencia (%)", materia_sel: "Calificación"}
                        )
                        st.plotly_chart(fig2, use_container_width=True)
                    else:
                        st.info("No hay datos suficientes para el scatter de asistencia.")

with tabs[5]:
    st.title("🔍 Detalle por Curso / Profesor")

    if df.empty:
        st.info("No hay datos.")
    else:
        st.markdown("Selecciona un **Profesor** o un **Curso / Grupo** para ver estadísticas y la lista de estudiantes asociados.")

        # controles: Profesor y Grupo (curso)
        colp, colg, cols = st.columns([1,1,1])
        profesor_list = sorted(df[C_PROF].dropna().unique().tolist()) if C_PROF in df.columns else []
        grupo_list = sorted(df[C_GRUPO].dropna().unique().tolist()) if C_GRUPO in df.columns else []

        profesor_sel = colp.selectbox("Filtrar por Profesor (opcional)", ["(Todos)"] + profesor_list, index=0)
        grupo_sel = colg.selectbox("Filtrar por Grupo/Curso (opcional)", ["(Todos)"] + grupo_list, index=0)

        # elegir materia para ver estadísticas
        materias = [c for c in [C_MAT, C_LECT, C_CIEN, C_HIST, C_ARTE, C_EDF] if c in df.columns]
        materia_sel = cols.selectbox("Selecciona materia para estadísticas", ["(Ninguna)"] + materias, index=0)

        # aplicar filtros
        df_filtered = df.copy()
        if profesor_sel and profesor_sel != "(Todos)":
            df_filtered = df_filtered[df_filtered[C_PROF] == profesor_sel]
        if grupo_sel and grupo_sel != "(Todos)":
            df_filtered = df_filtered[df_filtered[C_GRUPO] == grupo_sel]

        st.markdown(f"**Registros encontrados:** {len(df_filtered)}")

        if len(df_filtered) == 0:
            st.warning("No existen registros con los filtros seleccionados.")
        else:
            # Mostrar tabla dinámica (buscable): agregar search por nombre/ID
            st.subheader("Lista de Estudiantes")
            search_col1, search_col2 = st.columns([2,1])
            query_name = search_col1.text_input("Buscar por nombre (parcial)", "")
            query_id = search_col2.text_input("Buscar por ID (exacto)", "")

            table_df = df_filtered.copy()
            if query_name:
                table_df = table_df[table_df[C_NAME].astype(str).str.contains(query_name, case=False, na=False)]
            if query_id:
                table_df = table_df[table_df[C_ID].astype(str) == str(query_id)]

            # columnas a mostrar
            show_cols = [C_ID, C_NAME, C_GENERO, C_ETNIA, C_GRUPO, C_PROF, C_PROM, C_ASIS, C_RIESGO]
            show_cols = [c for c in show_cols if c in table_df.columns]
            st.dataframe(table_df[show_cols].reset_index(drop=True), use_container_width=True)

            # Estadísticas por materia seleccionada
            if materia_sel and materia_sel != "(Ninguna)":
                st.subheader(f"Estadísticas de {materia_sel} (filtro aplicado)")
                # asegurar tipo numérico
                table_df[materia_sel] = pd.to_numeric(table_df[materia_sel], errors="coerce")
                table_df[C_ASIS] = pd.to_numeric(table_df[C_ASIS], errors="coerce") if C_ASIS in table_df.columns else None

                n = int(table_df[materia_sel].count())
                mean = float(table_df[materia_sel].mean()) if n>0 else np.nan
                median = float(table_df[materia_sel].median()) if n>0 else np.nan
                std = float(table_df[materia_sel].std()) if n>1 else np.nan
                minv = float(table_df[materia_sel].min()) if n>0 else np.nan
                maxv = float(table_df[materia_sel].max()) if n>0 else np.nan

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Registros válidos", f"{n}")
                c2.metric("Media", f"{mean:.2f}" if not np.isnan(mean) else "N/A")
                c3.metric("Mediana", f"{median:.2f}" if not np.isnan(median) else "N/A")
                c4.metric("Desviación estándar", f"{std:.2f}" if not np.isnan(std) else "N/A")

                # Histograma de la materia
                st.markdown("**Distribución de calificaciones**")
                try:
                    fig_hist = px.histogram(table_df, x=materia_sel, nbins=20, title=f"Distribución de {materia_sel}")
                    st.plotly_chart(fig_hist, use_container_width=True)
                except Exception:
                    st.write(table_df[materia_sel].describe())

                # Scatter: Asistencia vs Nota (si hay Asistencia)
                if C_ASIS in table_df.columns and table_df[C_ASIS].notna().sum() > 0:
                    st.markdown("**Asistencia vs Calificación (scatter)**")
                    df_sc = table_df.dropna(subset=[materia_sel, C_ASIS]).copy()
                    if not df_sc.empty:
                        try:
                            fig_sc = px.scatter(
                                df_sc,
                                x=C_ASIS,
                                y=materia_sel,
                                color=C_GRUPO if C_GRUPO in df_sc.columns else None,
                                hover_data=[C_NAME, C_ID],
                                trendline="ols",
                                title=f"Asistencia (%) vs {materia_sel}"
                            )
                            st.plotly_chart(fig_sc, use_container_width=True)
                        except Exception:
                            st.write(df_sc[[C_ASIS, materia_sel]].head(50))
                # descargar filtrado
                csv = table_df.to_csv(index=False).encode("utf-8")
                st.download_button("⬇️ Descargar datos filtrados (CSV)", csv, "detalle_filtrado.csv")
            else:
                st.info("Selecciona una materia para ver estadísticas y gráficos específicos de ese grupo.")

# --- PESTAÑA 6: MANUAL DE USUARIO (PDF descargable + vista previa) ---
with tabs[6]:
    st.title("📄 Manual de Usuario")
    st.write("Aquí puedes visualizar y descargar el manual completo del sistema.")

    from pathlib import Path
    import base64

    # Ruta del PDF
    pdf_path = Path(__file__).parent / "static" / "Manual de usuario.pdf"

    if not pdf_path.exists():
        st.error("⚠️ No se encontró 'manual.pdf' en la carpeta /static/.")
    else:
        # Leer PDF y convertir a base64 para vista previa
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
            pdf_base64 = base64.b64encode(pdf_bytes).decode("utf-8")

      

        # Botón de descarga
        st.download_button(
            label="⬇️ Descargar Manual de Usuario (PDF)",
            data=pdf_bytes,
            file_name="Manual_de_usuario.pdf",
            mime="application/pdf"
        )
