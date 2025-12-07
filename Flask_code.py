import os
from flask import Flask, render_template, request, session, redirect, url_for
from web3 import Web3
from solana.keypair import Keypair
from solana.rpc.api import Client as SolanaClient
from solana.transaction import Transaction
from solana.system_program import TransferParams, transfer
from solana.publickey import PublicKey

app = Flask(__name__)
app.secret_key = os.urandom(32)

ETHEREUM_RPC = 'https://goerli.infura.io/v3/YOUR_INFURA_PROJECT_ID'  # Replace!
w3 = Web3(Web3.HTTPProvider(ETHEREUM_RPC))
solana_client = SolanaClient("https://api.devnet.solana.com")

@app.route("/", methods=["GET", "POST"])
def index():
    result = {}
    wallet_type = request.form.get("wallet_type", "ethereum")

    # Generate wallet
    if request.method == "POST" and "generate" in request.form:
        if wallet_type == "ethereum":
            acct = w3.eth.account.create()
            session["eth_key"] = acct.key.hex()
            result["address"] = acct.address
            balance = w3.eth.get_balance(acct.address)
            result["balance"] = w3.fromWei(balance, 'ether')
        elif wallet_type == "solana":
            keypair = Keypair()
            session["sol_private"] = keypair.seed.hex()
            result["address"] = str(keypair.public_key)
            balance = solana_client.get_balance(keypair.public_key)["result"]["value"] / 1e9
            result["balance"] = balance

    # Send transaction
    if request.method == "POST" and "send" in request.form:
        if wallet_type == "ethereum":
            eth_private = session.get("eth_key")
            recipient = request.form.get("recipient")
            eth_amount = float(request.form.get("amount", 0))
            acct = w3.eth.account.from_key(bytes.fromhex(eth_private.replace('0x','')))
            nonce = w3.eth.get_transaction_count(acct.address)
            tx = {
                'nonce': nonce,
                'to': recipient,
                'value': w3.toWei(eth_amount, 'ether'),
                'gas': 21000,
                'gasPrice': w3.toWei('10', 'gwei'),
            }
            signed_tx = w3.eth.account.sign_transaction(tx, private_key=eth_private)
            tx_hash = w3.eth.send_raw_transaction(signed_tx.rawTransaction)
            result["sent"] = f"Tx hash: {w3.toHex(tx_hash)}"
            result["address"] = acct.address
            balance = w3.eth.get_balance(acct.address)
            result["balance"] = w3.fromWei(balance, 'ether')
        elif wallet_type == "solana":
            sol_private_hex = session.get("sol_private")
            sender = Keypair.from_seed(bytes.fromhex(sol_private_hex))
            recipient = request.form.get("recipient")
            sol_amount = float(request.form.get("amount", 0))
            tx = Transaction()
            dest_pub = PublicKey(recipient)
            lamports = int(sol_amount * 1e9)
            tx.add(transfer(TransferParams(
                from_pubkey=sender.public_key,
                to_pubkey=dest_pub,
                lamports=lamports
            )))
            resp = solana_client.send_transaction(tx, sender)
            result["sent"] = f"Solana Tx signature: {resp['result']}"
            result["address"] = str(sender.public_key)
            balance = solana_client.get_balance(sender.public_key)["result"]["value"] / 1e9
            result["balance"] = balance

    return render_template("index.html", result=result, wallet_type=wallet_type)

if __name__ == "__main__":
    app.run(debug=True)