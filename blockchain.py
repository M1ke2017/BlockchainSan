import json, time, hashlib, binascii
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict
from ecdsa import SigningKey, SECP256k1, VerifyingKey, BadSignatureError

DIFFICULTY_PREFIX = "0000"   # zwiększ/zmniejsz liczbę zer, żeby zmienić trudność
BLOCK_REWARD = 50

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def merkle_root(tx_hashes: List[str]) -> str:
    if not tx_hashes:
        return sha256(b"")
    layer = tx_hashes[:]
    while len(layer) > 1:
        nxt = []
        for i in range(0, len(layer), 2):
            a = layer[i]
            b = layer[i+1] if i+1 < len(layer) else a
            nxt.append(sha256((a+b).encode()))
        layer = nxt
    return layer[0]

@dataclass
class Tx:
    sender: str   # hex public key (compressed) or 'COINBASE' or 'MINT'
    to: str
    amount: int
    signature: Optional[str] = None
    note: Optional[str] = None

    def core_dict(self):
        return {"sender": self.sender, "to": self.to, "amount": self.amount, "note": self.note}

    def to_bytes(self) -> bytes:
        return json.dumps(self.core_dict(), sort_keys=True).encode()

    def txid(self) -> str:
        return sha256(self.to_bytes() + (self.signature or b"").__str__().encode())

@dataclass
class Block:
    index: int
    prev_hash: str
    timestamp: float
    nonce: int
    txs: List[Tx]
    merkle: str = field(init=False)

    def __post_init__(self):
        self.merkle = merkle_root([t.txid() for t in self.txs])

    def header(self) -> bytes:
        d = {
            "index": self.index,
            "prev_hash": self.prev_hash,
            "timestamp": int(self.timestamp),
            "nonce": self.nonce,
            "merkle": self.merkle,
        }
        return json.dumps(d, sort_keys=True).encode()

    def hash(self) -> str:
        return sha256(self.header())

class Blockchain:
    def __init__(self):
        self.chain: List[Block] = []
        self.mempool: List[Tx] = []
        self.balances: Dict[str, int] = {}  # account-based model
        self.minters: Dict[str, bool] = {}  # addresses allowed to call mint (owner governance)

        if not self.chain:
            genesis = Block(index=0, prev_hash="0"*64, timestamp=time.time(), nonce=0, txs=[])
            genesis = self._mine_block(genesis, mining=False)
            self.chain.append(genesis)

    # ---------- Portfele ----------
    @staticmethod
    def new_wallet():
        sk = SigningKey.generate(curve=SECP256k1)
        vk = sk.get_verifying_key()
        pub = binascii.hexlify(vk.to_string("compressed")).decode()
        priv = binascii.hexlify(sk.to_string()).decode()
        return pub, priv

    @staticmethod
    def sign_tx(tx: Tx, priv_hex: str) -> Tx:
        sk = SigningKey.from_string(binascii.unhexlify(priv_hex), curve=SECP256k1)
        sig = sk.sign(tx.to_bytes())
        tx.signature = binascii.hexlify(sig).decode()
        return tx

    @staticmethod
    def verify_sig(tx: Tx) -> bool:
        if tx.sender in ("COINBASE", "MINT"):
            return True
        try:
            vk = VerifyingKey.from_string(binascii.unhexlify(tx.sender), curve=SECP256k1)
            sig = binascii.unhexlify(tx.signature or "")
            vk.verify(sig, tx.to_bytes())
            return True
        except (BadSignatureError, Exception):
            return False

    # ---------- Transakcje ----------
    def add_tx(self, tx: Tx) -> bool:
        if not self.verify_sig(tx):
            return False
        if tx.sender not in ("COINBASE", "MINT"):
            if self.balances.get(tx.sender, 0) < tx.amount:
                return False
            self.balances[tx.sender] -= tx.amount
        self.balances[tx.to] = self.balances.get(tx.to, 0) + tx.amount
        self.mempool.append(tx)
        return True

    # Permissioned mint (like ERC-20 owner mint)
    def mint(self, minter_addr: str, to: str, amount: int) -> bool:
        if not self.minters.get(minter_addr, False):
            return False
        tx = Tx(sender="MINT", to=to, amount=amount, note="owner mint")
        return self.add_tx(tx)

    # ---------- Mining (PoW) ----------
    def mine(self, miner_address: str) -> Block:
        reward = Tx(sender="COINBASE", to=miner_address, amount=BLOCK_REWARD, note="block reward")
        txs = [reward] + self.mempool
        block = Block(
            index=len(self.chain),
            prev_hash=self.chain[-1].hash(),
            timestamp=time.time(),
            nonce=0,
            txs=txs
        )
        mined = self._mine_block(block)
        self.chain.append(mined)
        self.mempool = []
        return mined

    def _mine_block(self, block: Block, mining=True) -> Block:
        if mining:
            block.merkle = merkle_root([t.txid() for t in block.txs])
        while not block.hash().startswith(DIFFICULTY_PREFIX):
            block.nonce += 1
        return block

    # ---------- Validacja ----------
    def valid_chain(self) -> bool:
        for i, b in enumerate(self.chain):
            if i == 0:
                if b.prev_hash != "0"*64: return False
            else:
                if b.prev_hash != self.chain[i-1].hash(): return False
            if not b.hash().startswith(DIFFICULTY_PREFIX): return False
        return True

    # ---------- Serializacja ----------
    def to_json(self) -> str:
        return json.dumps({
            "chain": [
                {
                    "index": b.index,
                    "prev_hash": b.prev_hash,
                    "timestamp": b.timestamp,
                    "nonce": b.nonce,
                    "merkle": b.merkle,
                    "hash": b.hash(),
                    "txs": [asdict(t) | {"txid": t.txid()} for t in b.txs],
                } for b in self.chain
            ],
            "mempool": [asdict(t) | {"txid": t.txid()} for t in self.mempool],
            "balances": self.balances,
            "minters": self.minters
        }, indent=2)

    @staticmethod
    def from_json(s: str) -> "Blockchain":
        data = json.loads(s)
        bc = Blockchain()
        bc.chain = []
        for b in data["chain"]:
            txs = [Tx(**{k:v for k,v in t.items() if k in {"sender","to","amount","signature","note"}}) for t in b["txs"]]
            blk = Block(index=b["index"], prev_hash=b["prev_hash"], timestamp=b["timestamp"], nonce=b["nonce"], txs=txs)
            bc.chain.append(blk)
        bc.mempool = [Tx(**{k:v for k,v in t.items() if k in {"sender","to","amount","signature","note"}}) for t in data.get("mempool", [])]
        bc.balances = {k:int(v) for k,v in data.get("balances", {}).items()}
        bc.minters = {k:bool(v) for k,v in data.get("minters", {}).items()}
        return bc
