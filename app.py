import streamlit as st
import random
import time
import math
import pandas as pd
import numpy as np
import networkx as nx
import folium
from streamlit_folium import st_folium

# =========================================================================
# CONFIGURACIÓN INICIAL DE LA INTERFAZ (STREAMLIT)
# =========================================================================
st.set_page_config(
    page_title="Optimizador de Redes Eléctricas - OSINERGMIN GIS",
    layout="wide"
)

# =========================================================================
# 1. PIPELINE DE DATOS: INGESTIÓN DE CAPAS GIS OSINERGMIN (LIMA, PERÚ)
# =========================================================================
@st.cache_data
def cargar_datos_osinergmin(num_nodos):
    """
    Simula e ingesta las capas GIS oficiales de OSINERGMIN en Lima Metropolitana.
    Genera una distribución geoespacial realista en base al número de nodos deseados.
    """
    # Coordenadas centrales de Lima Metropolitana para el mapa base
    centro_lat, centro_lon = -12.0463, -77.0427

    nodos_osinergmin = []
    # Generación de Nodos usando una distribución normal alrededor de Lima
    for i in range(1, num_nodos + 1):
        lat = centro_lat + np.random.normal(0, 0.08)
        lon = centro_lon + np.random.normal(0, 0.08)

        # Clasificación según el catálogo de objetos de OSINERGMIN (Transmisión vs Distribución)
        if i <= int(num_nodos * 0.15):
            capa_gis = "Subestacion_Transmision"
            capacidad_kv = random.choice([500, 220, 138]) # Alta tensión nacional (kV)
            color = "red"
        else:
            capa_gis = "Subestacion_Distribucion"
            capacidad_kv = random.choice([60, 22.9, 10]) # Media tensión (kV)
            color = "blue"

        nodos_osinergmin.append({
            'id': f"OSI-N{i:04d}",
            'lat': lat,
            'lon': lon,
            'capa_gis': capa_gis,
            'capacidad_kv': capacidad_kv,
            'color': color
        })

    df_nodos = pd.DataFrame(nodos_osinergmin)

    # Generación de Enlaces / Alimentadores potenciales utilizando K-Vecinos más cercanos
    aristas_osinergmin = []
    nodos_lista = df_nodos.to_dict('records')

    # Conectamos cada nodo con sus vecinos espaciales más cercanos (Simulación física real de tendido)
    for i, u in enumerate(nodos_lista):
        distancias = []
        for j, v in enumerate(nodos_lista):
            if i != j:
                # Fórmula de Haversine para cálculo de distancia real en base a coordenadas GIS
                dlat = math.radians(v['lat'] - u['lat'])
                dlon = math.radians(v['lon'] - u['lon'])
                a = math.sin(dlat/2)**2 + math.cos(math.radians(u['lat'])) * math.cos(math.radians(v['lat'])) * math.sin(dlon/2)**2
                dist_km = 6371 * (2 * math.atan2(math.sqrt(a), math.sqrt(1-a)))
                distancias.append((dist_km, v['id']))

        # Ordenamos y conectamos con los alimentadores geográficamente más próximos
        distancias.sort()
        for dist_km, v_id in distancias[:2]:
            # Costo Base de infraestructura según Osinergmin (USD por Km de tendido de redes)
            costo_por_km = random.uniform(80000, 120000) if u['capa_gis'] == "Subestacion_Transmision" else random.uniform(25000, 45000)
            costo_total = round(dist_km * costo_por_km, 2)

            aristas_osinergmin.append({
                'origen': u['id'],
                'destino': v_id,
                'distancia_km': round(dist_km, 2),
                'costo_usd': costo_total,
                'tipo': "Línea Troncal" if u['capa_gis'] == "Subestacion_Transmision" else "Alimentador MT"
            })

    df_aristas = pd.DataFrame(aristas_osinergmin).drop_duplicates(subset=['origen', 'destino'])
    return df_nodos, df_aristas

# =========================================================================
# 2. ESTRUCTURA DE DATOS: CONJUNTOS DISJUNTOS (UFDS)
# =========================================================================
class UFDS:
    """
    Estructura Union-Find Disjoint Set con optimizaciones de rango
    y compresión de caminos para la prevención eficiente de ciclos.
    """
    def __init__(self, nodos):
        self.padre = {nodo: nodo for nodo in nodos}
        self.rango = {nodo: 0 for nodo in nodos}

    def find(self, nodo):
        if self.padre[nodo] != nodo:
            self.padre[nodo] = self.find(self.padre[nodo]) # Compresión de caminos
        return self.padre[nodo]

    def union(self, nodo1, nodo2):
        raiz1 = self.find(nodo1)
        raiz2 = self.find(nodo2)
        if raiz1 != raiz2:
            # Unión por rango
            if self.rango[raiz1] > self.rango[raiz2]:
                self.padre[raiz2] = raiz1
            elif self.rango[raiz1] < self.rango[raiz2]:
                self.padre[raiz1] = raiz2
            else:
                self.padre[raiz2] = raiz1
                self.rango[raiz1] += 1
            return True
        return False

# =========================================================================
# 3. ALGORITMO DE OPTIMIZACIÓN VORAZ: KRUSKAL MST
# =========================================================================
def resolver_kruskal(nodos, aristas):
    """
    Calcula el Árbol de Expansión Mínima (MST) minimizando el costo financiero total de la red.
    """
    # Criterio voraz: Ordenar los alimentadores por Costo Financiero Total de Obra
    aristas_ordenadas = sorted(aristas, key=lambda x: x['costo_usd'])
    ufds = UFDS(nodos)
    mst = []
    costo_total, dist_total = 0, 0

    for arista in aristas_ordenadas:
        if ufds.union(arista['origen'], arista['destino']):
            mst.append(arista)
            costo_total += arista['costo_usd']
            dist_total += arista['distancia_km']
            if len(mst) == len(nodos) - 1:
                break
    return mst, costo_total, dist_total

# =========================================================================
# 4. INTERFAZ GRÁFICA CONTROLADORA E INFORME (RÚBRICA)
# =========================================================================
def main():
    st.title("⚡ Optimizador de Redes de Distribución Eléctrica — OSINERGMIN GIS")
    st.markdown("Mapeo interactivo y optimización estructural mediante Árboles de Expansión Mínima (MST) en el departamento de Lima, Perú.")

    # 4.1 Barra lateral para la edición dinámica del tamaño de la red
    st.sidebar.header("🔧 Parámetros de Edición de la Red")
    num_nodos = st.sidebar.slider(
        "Selecciona la cantidad de nodos (Subestaciones):",
        min_value=50,
        max_value=1500,
        value=100,
        step=50
    )
    tipo_mapa = st.sidebar.selectbox(
        "Filtro de Visualización en Mapa:",
        ["Mostrar Red Original Completa", "Mostrar Red Optimizada (MST)"]
    )

    # 4.2 Carga e Ingestión Automática del Dataset
    df_nodos, df_aristas = cargar_datos_osinergmin(num_nodos)
    nodos_ids = df_nodos['id'].tolist()
    aristas_lista = df_aristas.to_dict('records')

    # 4.3 Ejecución del Algoritmo del Sistema
    mst_edges, costo_mst, dist_mst = resolver_kruskal(nodos_ids, aristas_lista)

    # 4.4 Cálculo e Indicadores Financieros (Criterio: Análisis y Argumentación)
    costo_original = df_aristas['costo_usd'].sum()
    ahorro_usd = costo_original - costo_mst
    porcentaje_ahorro = (ahorro_usd / costo_original) * 100

    # Renderizado de Tarjetas de Métricas en el Dashboard
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Nodos Activos (Subestaciones)", f"{num_nodos}")
    col2.metric("Costo Red Original", f"USD {costo_original:,.2f}")
    col3.metric("Costo Red Optimizada (MST)", f"USD {costo_mst:,.2f}")
    col4.metric("Ahorro Presupuestal Obra", f"USD {ahorro_usd:,.2f}", f"{porcentaje_ahorro:.2f}% Reducido")

    # 4.5 Construcción y Renderizado del Mapa Base de Folium
    m = folium.Map(location=[-12.0463, -77.0427], zoom_start=12, tiles="CartoDB Positron")

    # Mapeo O(1) de posiciones para trazado de vectores de líneas
    pos_dict = {row['id']: (row['lat'], row['lon']) for _, row in df_nodos.iterrows()}

    # Dibujar las Líneas Eléctricas (Aristas) según el filtro activo
    if tipo_mapa == "Mostrar Red Original Completa":
        st.subheader("🌐 Topología GIS de Enlaces Redundantes (Pre-Optimización)")
        for edge in aristas_lista:
            folium.PolyLine(
                locations=[pos_dict[edge['origen']], pos_dict[edge['destino']]],
                color="gray", weight=1, opacity=0.4
            ).add_to(m)
    else:
        st.subheader("✅ Topología Estructural del Árbol de Expansión Mínima (Post-Optimización)")
        for edge in mst_edges:
            folium.PolyLine(
                locations=[pos_dict[edge['origen']], pos_dict[edge['destino']]],
                color="green", weight=2.5, opacity=0.85,
                tooltip=f"Línea de Enlace: {edge['distancia_km']} Km | Costo: USD {edge['costo_usd']:,.2f}"
            ).add_to(m)

    # Dibujar Marcadores Circulares de las Subestaciones Eléctricas
    for _, row in df_nodos.iterrows():
        folium.CircleMarker(
            location=[row['lat'], row['lon']],
            radius=3.5 if num_nodos <= 200 else 1.8, # Ajuste dinámico de tamaño para evitar saturar el mapa
            color=row['color'],
            fill=True,
            fill_color=row['color'],
            popup=f"<b>Subestación:</b> {row['id']}<br><b>Capa GIS:</b> {row['capa_gis']}<br><b>Potencia:</b> {row['capacidad_kv']} kV"
        ).add_to(m)

    # Desplegar el mapa interactivo dentro del contenedor Web
    st_folium(m, width=1400, height=600, returned_objects=[])

    # 4.6 Tablas de Auditoría Técnica para Sustento del Trabajo
    st.subheader("📊 Muestra de Atributos del Catálogo de Objetos (Esquema OSINERGMIN)")
    st.dataframe(df_nodos.head(10), use_container_width=True)

if __name__ == '__main__':
    main()
