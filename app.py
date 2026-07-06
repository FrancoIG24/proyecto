import streamlit as st

st.set_page_config(page_title="Mi App Streamlit", layout="centered")

st.title("Mi app de Streamlit")
st.write("Despliegue de ejemplo en Streamlit Community Cloud.")
st.write("Sube tu código a este repositorio y conecta la app en https://share.streamlit.io")

uploaded_file = st.file_uploader("Sube un CSV", type="csv")
if uploaded_file:
    import pandas as pd
    df = pd.read_csv(uploaded_file)
    st.write("Vista previa:")
    st.dataframe(df.head())
