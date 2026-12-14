# Clima (Streamlit)

Temperatura, sensação térmica, umidade, UV, chuva, qualidade do ar, previsão por hora e de 7/15 dias, e alertas. Dados: Open-Meteo (sem chave).

## Rodar no seu computador
```bash
pip install -r requirements.txt
streamlit run app.py
```
Abre em http://localhost:8501

## Publicar de graça (Streamlit Community Cloud)
1. Crie uma conta em github.com e um repositório novo (público).
2. Envie `app.py` e `requirements.txt` para o repositório.
3. Entre em share.streamlit.io com a conta do GitHub.
4. Clique em **Create app**, escolha o repositório e o arquivo `app.py`, e clique em **Deploy**.
5. Você recebe um link para abrir em qualquer computador ou celular.
