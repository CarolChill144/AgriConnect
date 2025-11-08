// genkey.js — CommonJS version
const { Wallet } = require("ethers");

const wallet = Wallet.createRandom();

console.log("\n✅ NEW ARC TESTNET WALLET");
console.log("Address:", wallet.address);
console.log("Private Key:", wallet.privateKey);
