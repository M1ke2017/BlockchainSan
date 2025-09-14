#!/usr/bin/env python3
import streamlit as st
import json, time, binascii, io, numpy as np, pandas as pd, matplotlib.pyplot as plt
from blockchain import Blockchain, Tx
import matplotlib.pyplot as plt
import textwrap

st.set_page_config(page_title="BlockchainSAN", layout="wide")

# ---- Helpers ----
def init_state():
    if "bc" not in st.session_state:
        st.session_state.bc = Blockchain()
        st.session_state.wallets = {}   # name -> (pub, priv)
        # create default "Owner" wallet (minter)
        pub, priv = st.session_state.bc.new_wallet()
        st.session_state.wallets["Owner"] = (pub, priv)
        st.session_state.active = "Owner"
        st.session_state.bc.minters[pub] = True  # owner has mint permission
        # give owner some initial coins via mint into mempool and mine a block
        st.session_state.bc.mint(pub, pub, 1_000)
        st.session_state.bc.mine(pub)
    if "price_series" not in st.session_state:
        t = np.arange(0, 50)
        price = simulate_price_series(1.0, 0.10, 0.30, len(t), seed=42)  # 50 steps
        st.session_state.price_series = pd.DataFrame({"step": t, "price": price})

def simulate_price_series(p0, mu, sigma, n, seed=None):
    rng = np.random.default_rng(seed)
    dt = 1.0
    prices = [p0]
    for _ in range(n-1):
        shock = (mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * rng.standard_normal()
        prices.append(prices[-1] * np.exp(shock))
    return np.array(prices)

def export_state_download(bc: Blockchain):
    j = bc.to_json().encode()
    st.download_button("Pobierz stan łańcucha (JSON)", data=j, file_name="blockchain_state.json", mime="application/json")

def diagram():
    fig, ax = plt.subplots(figsize=(10, 3))
    # ustawiamy tło na czarne
    fig.patch.set_facecolor("black")
    ax.set_facecolor("black")
    ax.axis("off")

    def box(x, y, w, h, text):
        rect = plt.Rectangle((x, y), w, h, fill=False, 
                             linewidth=2, edgecolor="white")
        ax.add_patch(rect)
        wrapped = "\n".join(textwrap.wrap(text, width=20))
        ax.text(x + w/2, y + h/2, wrapped, 
                ha="center", va="center", fontsize=12, 
                color="white")

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="->", lw=1.5, color="white"))

    # pozycje boxów
    b1 = (0.05, 0.35, 0.22, 0.25)
    b2 = (0.35, 0.35, 0.18, 0.25)
    b3 = (0.58, 0.35, 0.20, 0.25)
    b4 = (0.80, 0.35, 0.19, 0.25)

    box(*b1, "1) Transakcja (podpis)")
    box(*b2, "2) Mempool")
    box(*b3, "3) Kopanie PoW (nonce)")
    box(*b4, "4) Blok w łańcuchu (hash, merkle)")

    # strzałki między boxami (środek prawej -> środek lewej)
    def center_right(b): return (b[0] + b[2], b[1] + b[3]/2)
    def center_left(b):  return (b[0], b[1] + b[3]/2)

    arrow(*center_right(b1), *center_left(b2))
    arrow(*center_right(b2), *center_left(b3))
    arrow(*center_right(b3), *center_left(b4))

    plt.tight_layout()
    st.pyplot(fig, use_container_width=True)

init_state()
bc: Blockchain = st.session_state.bc

# ---- MAIN ----
st.title("Edukacyjny Blockchain")
st.caption("Cały łańcuch + moneta w jednym projekcie. Podpisy ECDSA, mempool, kopanie (PoW), mint właściciela oraz wykres ceny.")

tab1, tab_portfel, tab2, tab3, tab4 = st.tabs(
    ["📘 Teoria", "👛 Portfel", "🔗 Łańcuch i transakcje", "💼 Salda i portfele", "📈 Wykres ceny"]
)

with tab1:
    st.header("📘 Czym jest blockchain?")
    
    st.markdown("""
    <h3 style="color:#2196F3">Definicja</h3>
    Blockchain to <span style="color:orange"><b>rozproszona, niezmienna baza danych</b></span>, 
    w której informacje zapisywane są w kolejnych blokach połączonych kryptograficznie.
    """, unsafe_allow_html=True)

    st.markdown("""
    <b style="color:#2196F3">Budowa bloku:</b><br>
    - hash poprzedniego bloku<br>
    - znacznik czasu<br>
    - nonce (liczba do znalezienia w PoW)<br>
    - merkle root (skrót transakcji)<br>
    - lista transakcji
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <h3 style="color:#4CAF50">Konsensus</h3>
    <ul>
      <li><span style="color:#4CAF50"><b>Proof-of-Work (PoW):</b></span> górnik szuka <i>nonce</i>, aż hash zacznie się od wymaganej liczby zer.</li>
      <li><span style="color:#FF9800"><b>Proof-of-Stake (PoS):</b></span> walidatorzy losowani proporcjonalnie do liczby posiadanych monet.</li>
    </ul>
    """, unsafe_allow_html=True)

    st.markdown("""
    <h3 style="color:#9C27B0">Transakcje</h3>
    - Podpisywane <span style="color:red"><b>kluczem prywatnym</b></span>  
    - Weryfikowane przez sieć przy pomocy <span style="color:green"><b>klucza publicznego</b></span>  
    - Zapobiegają fałszerstwom i podwójnemu wydaniu monet
    """, unsafe_allow_html=True)

    st.markdown("""
    <h3 style="color:#E91E63">Mempool i finalność</h3>
    <ol>
      <li>Transakcja trafia najpierw do <b style="color:#FF5722">mempoola</b> (kolejki).</li>
      <li>Górnik wybiera transakcje i pakuje je do bloku.</li>
      <li>Po kilku kolejnych blokach transakcja staje się <b style="color:green">nieodwracalna (finalność)</b>.</li>
    </ol>
    """, unsafe_allow_html=True)

    st.markdown("""
    <h3 style="color:#795548">Coin vs Token</h3>
    <ul>
      <li><span style="color:#2196F3"><b>Coin:</b></span> natywna waluta sieci (np. BTC, ETH).</li>
      <li><span style="color:#FF9800"><b>Token:</b></span> tworzony na istniejącym blockchainie (np. ERC-20 na Ethereum, stablecoiny).</li>
    </ul>
    <p>👉 W tym projekcie łączymy oba podejścia:</p>
    <ul>
      <li><b style="color:#4CAF50">coin z nagrody za blok (coinbase)</b></li>
      <li><b style="color:#9C27B0">funkcja mint tokena</b> kontrolowana przez właściciela</li>
    </ul>
    """, unsafe_allow_html=True)

    st.markdown("""
<h3 style="color:#3F51B5">Zastosowania blockchaina</h3>
<ul>
  <li style="color:#E91E63"><b>Kryptowaluty i płatności</b></li>
  <li style="color:#9C27B0"><b>NFT i sztuka cyfrowa</b></li>
  <li style="color:#4CAF50"><b>Logistyka i łańcuchy dostaw</b></li>
  <li style="color:#2196F3"><b>Rejestry medyczne i dokumenty</b></li>
  <li style="color:#FF9800"><b>Podpisy cyfrowe, notariat elektroniczny</b></li>
  <li style="color:#795548"><b>Głosowania i DAO</b></li>
</ul>
""", unsafe_allow_html=True)
    
    st.subheader("Schemat przepływu (uproszczony)")
    diagram()

with tab_portfel:
    st.header("Portfele i akcje")

    col_left, col_right = st.columns([1, 1], gap="large")

    # --- LEWA: zarządzanie portfelami ---
    with col_left:
        st.subheader("Portfele")
        # wybór aktywnego
        if st.session_state.wallets:
            st.session_state.active = st.selectbox(
                "Aktywny portfel", 
                list(st.session_state.wallets.keys()), 
                index=list(st.session_state.wallets.keys()).index(st.session_state.active)
            )

        # tworzenie nowego
        st.markdown("**Utwórz nowy portfel**")
        new_name = st.text_input("Nazwa nowego portfela", value="Alice", key="new_wallet_name")
        if st.button("Utwórz portfel", key="create_wallet_btn"):
            if new_name in st.session_state.wallets:
                st.warning("Taka nazwa już istnieje.")
            else:
                pub, priv = bc.new_wallet()
                st.session_state.wallets[new_name] = (pub, priv)
                st.session_state.active = new_name
                st.success(f"Utworzono portfel {new_name}")

        # klucze aktywnego
        if st.session_state.active in st.session_state.wallets:
            apub, apriv = st.session_state.wallets[st.session_state.active]
            st.markdown("**Klucze aktywnego portfela**")
            st.code(f"PUBLIC: {apub}\nPRIVATE: {apriv}", language="text")

        # uprawnienie do mint
        if st.session_state.active:
            apub, _ = st.session_state.wallets[st.session_state.active]
            has_perm = bc.minters.get(apub, False)
            st.markdown("**Uprawnienia**")
            perm_toggle = st.toggle("Uprawnienie do mint (owner)", value=has_perm, key="perm_toggle_center")
            bc.minters[apub] = bool(perm_toggle)

    # --- PRAWA: akcje na łańcuchu ---
    with col_right:
        st.subheader("Akcje")

        # kopanie
        st.markdown("**Kopanie (PoW)**")
        miner_name = st.selectbox("Kop z portfela", list(st.session_state.wallets.keys()), key="miner_name")
        if st.button("Wykop blok (nagroda)", key="mine_btn"):
            miner_pub = st.session_state.wallets[miner_name][0]
            blk = bc.mine(miner_pub)
            st.success(f"Wykopano blok #{blk.index}")

        st.divider()

        # mint
        st.markdown("**Mint (tylko portfel z uprawnieniem)**")
        minter = st.selectbox("Minter", list(st.session_state.wallets.keys()), key="minter_select")
        to = st.selectbox("Odbiorca mint", list(st.session_state.wallets.keys()), key="mint_to_select")
        amount_mint = st.number_input("Kwota (mint)", min_value=1, value=10, step=1, key="amount_mint")
        if st.button("Mintuj do odbiorcy", key="mint_btn"):
            minter_pub = st.session_state.wallets[minter][0]
            to_pub = st.session_state.wallets[to][0]
            ok = bc.mint(minter_pub, to_pub, int(amount_mint))
            if ok:
                st.info("Dodano transakcję mint do mempoolu – wykop blok, by sfinalizować.")
            else:
                st.error("Brak uprawnienia do mint dla wybranego portfela.")

        st.divider()

        # transfer
        st.markdown("**Transfer**")
        sender = st.selectbox("Nadawca", list(st.session_state.wallets.keys()), key="sender_select")
        receiver = st.selectbox("Odbiorca", list(st.session_state.wallets.keys()), key="receiver_select")
        amount = st.number_input("Kwota (transfer)", min_value=1, value=5, step=1, key="amount_transfer_center")
        note = st.text_input("Notatka (opcjonalnie)", value="user transfer", key="transfer_note")
        if st.button("Wyślij (do mempoolu)", key="send_btn"):
            sender_pub, sender_priv = st.session_state.wallets[sender]
            receiver_pub, _ = st.session_state.wallets[receiver]
            tx = Tx(sender=sender_pub, to=receiver_pub, amount=int(amount), note=note or None)
            tx = bc.sign_tx(tx, sender_priv)
            ok = bc.add_tx(tx)
            if ok:
                st.info("Transakcja dodana do mempoolu – wykop blok, by sfinalizować.")
            else:
                st.error("Błąd: podpis lub niewystarczające środki.")

with tab2:
    colA, colB = st.columns([2,1], gap="large")
    with colA:
        st.subheader("Łańcuch bloków")
        st.text(f"Łańcuch poprawny: {bc.valid_chain()}")
        st.json(json.loads(bc.to_json()))
        export_state_download(bc)
    with colB:
        st.subheader("Mempool")
        mem = [t.__dict__ | {"txid": t.txid()} for t in bc.mempool]
        st.json(mem)

with tab3:
    st.subheader("Salda portfeli")
    rows = []
    for name,(pub,priv) in st.session_state.wallets.items():
        rows.append({"name": name, "public": pub, "balance": bc.balances.get(pub, 0)})
    df = pd.DataFrame(rows).sort_values("name")
    st.dataframe(df, use_container_width=True)
    st.markdown("**Uwaga:** prywatny klucz (hex) służy do podpisywania i nigdzie nie jest wysyłany poza aplikację.")

with tab4:
    st.subheader("Symulacja ceny Twojej monety")
    st.markdown("Prosta symulacja GBM – ustaw parametry i wygeneruj serię czasową (to nie porada inwestycyjna).")
    p0 = st.number_input("Cena początkowa", min_value=0.01, value=1.0, step=0.1)
    mu = st.slider("Średni wzrost (μ)", min_value=-1.0, max_value=1.0, value=0.10, step=0.01)
    sigma = st.slider("Zmienność (σ)", min_value=0.0, max_value=2.0, value=0.30, step=0.01)
    nsteps = st.slider("Liczba kroków", min_value=20, max_value=500, value=100, step=10)
    seed = st.number_input("Ziarno losowości (dla powtarzalności)", min_value=0, value=42, step=1)

    if st.button("Generuj serię"):
        price = simulate_price_series(float(p0), float(mu), float(sigma), int(nsteps), seed=int(seed))
        st.session_state.price_series = pd.DataFrame({"step": np.arange(len(price)), "price": price})

    st.line_chart(st.session_state.price_series, x="step", y="price", use_container_width=True)
    st.caption("Model: dS = μS dt + σS dW (GBM).")



st.divider()
