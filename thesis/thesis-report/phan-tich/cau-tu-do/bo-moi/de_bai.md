# Đề bài: viết 40 câu hỏi về dữ liệu Ethereum

Có một hệ thống nhận câu hỏi bằng tiếng Việt hoặc tiếng Anh về dữ liệu Ethereum và trả lời bằng một câu
truy vấn SQL chạy trên cơ sở dữ liệu dưới đây. Bạn đóng vai nhiều người dùng khác nhau và viết câu hỏi cho nó.
Bộ câu này dùng để đo hệ thống, nên bạn không được biết hệ thống hoạt động ra sao.

## Dữ liệu

Ethereum mainnet, **từ 2026-09-01 đến hết 2026-10-31 (giờ UTC)**, bốn bảng:

```sql
-- Every transaction of September–October 2026 (UTC), with its receipt.
CREATE TABLE transactions (
  hash VARCHAR,  -- Hash of the transaction. Examples: '0x00001ee0b8390730c24261f11da8c2b69aed837308f50c1d0c1f5dfbc3e0b569', '0x00007182a94e5e974b69bcdc0b36b6daa2205699021d3ca5157bc6baad8aaa00'
  nonce BIGINT,  -- The number of transactions made by the sender prior to this one. Examples: '0', '1'
  transaction_index BIGINT,  -- Integer of the transactions index position in the block. Examples: '0', '1'
  from_address VARCHAR,  -- Address of the sender. Examples: '0x9430801ebaf509ad49202aabc5f5bc6fd8a3daf8', '0x8393153f2bf8b2ae0c9f04d5910a4e358a74e404'
  to_address VARCHAR,  -- Address of the receiver. null when its a contract creation transaction. Examples: '0xdac17f958d2ee523a2206206994597c13d831ec7', '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48'
  value DECIMAL(38,0),  -- Value transferred in Wei. Examples: '0', '2000000000000000'
  gas BIGINT,  -- Gas provided by the sender. Examples: '21000', '55470'
  gas_price BIGINT,  -- Gas price provided by the sender in Wei. Examples: '125000000', '80000000'
  max_fee_per_gas BIGINT,  -- Total fee that covers both base and priority fees. Examples: '2000000000', '80000000'
  max_priority_fee_per_gas BIGINT,  -- Fee given to miners to incentivize them to include the transaction. Examples: '200000000', '2000000000'
  transaction_type BIGINT,  -- Transaction type. Examples: '2', '0'
  receipt_status BIGINT,  -- Either 1 (success) or 0 (failure) (post Byzantium). Examples: '1', '0'
  receipt_gas_used BIGINT,  -- The amount of gas used by this specific transaction alone. Examples: '21000', '41309'
  receipt_cumulative_gas_used BIGINT,  -- The total amount of gas used when this transaction was executed in the block. Examples: '21000', '42000'
  receipt_effective_gas_price BIGINT,  -- The actual value per gas deducted from the senders account. Replacement of gas_price after EIP-1559. Examples: '125000000', '80000000'
  receipt_contract_address VARCHAR,  -- The contract address created, if the transaction was a contract creation, otherwise null. Examples: '0x00ab09a1db4b8e3e420f0c9fc6b1e8ff02585385', '0x00e8c4b21fd80d2abc8fc33f14f003102ea56717'
  max_fee_per_blob_gas BIGINT,  -- The maximum fee a user is willing to pay per blob gas. Examples: '1000000000', '1650000000'
  receipt_blob_gas_price BIGINT,  -- Blob gas price. Examples: '4286447', '2549026'
  receipt_blob_gas_used BIGINT,  -- Blob gas used. Examples: '393216', '131072'
  blob_count BIGINT,  -- Number of blob versioned hashes of the transaction (length of BigQuery's blob_versioned_hashes). Examples: '0', '3'
  block_number BIGINT,  -- Block number where this transaction was in. Examples: '25879306', '25879019'
  block_timestamp TIMESTAMP  -- Timestamp of the block where this transaction was in. Examples: '2026-09-01 02:00:59', '2026-09-01 01:03:35'
);

-- Every decoded ERC-20/ERC-721 Transfer event of September–October 2026 (UTC).
CREATE TABLE token_transfers (
  transaction_hash VARCHAR,  -- Transaction hash. Examples: '0x9ddd00c7201a1a4b237d8ed16367ac8b3a54b69c622ea4c3aeb2644316e1fa59', '0xe0e98bbea5ec897217950510ad2935cc3ebf4c10efa4f0d687435562f569aec0'
  log_index BIGINT,  -- Log index in the transaction receipt. Examples: '1', '0'
  token_address VARCHAR,  -- ERC20 token address. Examples: '0xdac17f958d2ee523a2206206994597c13d831ec7', '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48'
  from_address VARCHAR,  -- Address of the sender. Examples: '0x0000000000000000000000000000000000000000', '0x000000000004444c5dc75cb358380d2e3de08a90'
  to_address VARCHAR,  -- Address of the receiver. Examples: '0x28c6c06298d514db089934071355e5743bf21d60', '0x000000000004444c5dc75cb358380d2e3de08a90'
  value VARCHAR,  -- Amount of tokens transferred (ERC20) / id of the token transferred (ERC721). Use safe_cast for casting to NUMERIC or FLOAT64. Examples: '0', '1'
  block_number BIGINT,  -- Block number where this transfer was in. Examples: '25879071', '25879095'
  block_timestamp TIMESTAMP  -- Timestamp of the block where this transfer was in. Examples: '2026-09-01 01:13:59', '2026-09-01 01:18:47'
);

-- Every Ethereum block of September–October 2026 (UTC).
CREATE TABLE blocks (
  number BIGINT,  -- The block number. Examples: '25878705', '25878706'
  hash VARCHAR,  -- Hash of the block. Examples: '0x00001c07aa548d99ad62575d24d38c8bc7ba9adfafbbac257403d5adf1ec17b0', '0x000042d61d5eda637a98ab9dd910e769a594a742b9563b7383ca2f585f019939'
  parent_hash VARCHAR,  -- Hash of the parent block. Examples: '0x00001c07aa548d99ad62575d24d38c8bc7ba9adfafbbac257403d5adf1ec17b0', '0x000042d61d5eda637a98ab9dd910e769a594a742b9563b7383ca2f585f019939'
  timestamp TIMESTAMP,  -- The timestamp for when the block was collated. Examples: '2026-09-01 00:00:11', '2026-09-01 00:00:23'
  miner VARCHAR,  -- The address of the beneficiary to whom the mining rewards were given. Examples: '0x4838b106fce9647bdf1e7877bf73ce8b0bad5f97', '0x396343362be2a4da1ce0c1c210945346fb82aa49'
  size BIGINT,  -- The size of this block in bytes. Examples: '1205', '148798'
  gas_limit BIGINT,  -- The maximum gas allowed in this block. Examples: '60000000', '59941408'
  gas_used BIGINT,  -- The total used gas by all transactions in this block. Examples: '0', '26185301'
  transaction_count BIGINT,  -- The number of transactions in the block. Examples: '227', '224'
  base_fee_per_gas BIGINT,  -- Protocol base fee per gas, which can move up or down. Examples: '49045353', '63138320'
  blob_gas_used BIGINT,  -- The total amount of blob gas consumed by transactions in the block. Examples: '0', '393216'
  excess_blob_gas BIGINT  -- A running total of blob gas consumed in excess of the target, prior to the block. This is used to set blob gas pricing. Examples: '178553567', '184505771'
);

-- Contracts that September–October 2026 touched (called, created, or emitting token transfers); one row per deployment.
CREATE TABLE contracts (
  address VARCHAR,  -- Address of the contract. Examples: '0x56e818623ef7a1987a430bd23cbb1b7dea76b2fa', '0x41e82e2ab541c969679a3f42a39ccd054061d765'
  is_erc20 BOOLEAN,  -- Whether this contract is an ERC20 contract. Examples: 'false', 'true'
  is_erc721 BOOLEAN,  -- Whether this contract is an ERC721 contract. Examples: 'false', 'true'
  block_number BIGINT,  -- Block number where this contract was created. Examples: '22027705', '22027709'
  block_timestamp TIMESTAMP  -- Timestamp of the block where this contract was created. Examples: '2025-03-12 02:08:59', '2025-03-12 02:09:47'
);
```

Kèm một danh bạ tên đã biết (tên -> địa chỉ). Chỉ các tên này có địa chỉ:

- **Giao thức, sàn, tổ chức:** 0x; 1inch; 1inch v2; 1inch v5; Aave; Across Protocol; Allbridge; Ambient Finance; Aori; Arbitrum; Arbitrum Foundation; Arbitrum Nova; Arbitrum One; Axelar; Balancer; Balancer V2; Balancer V3; Bancor; Base; Beacon Deposit Contract; Binance; Bitbank; Bitfinex; bitFlyer; Bitget; Bitkub; Bitstamp; Bitvavo; Blast; BloFin; Blur; BuilderNet; Bullish; Celer Network; Chainflip; Chainlink; Circle; Circle CCTP; Cobo; Coinbase; Coinbase Prime; Coincheck; Coinhako; CoinSpot; Compound; Convex Finance; CoW Protocol; Crypto.com; Curve; deBridge; Deribit; Dolomite; EigenLayer; ENS; Ethena; ether.fi; Euler; Frax Finance; Gate.io; Gearbox Protocol; Gemini; Gnosis; Gnosis Chain; HiFiSwap; HitBTC; Indodax; Ink; jaredfromsubway; Jump Trading; Kraken; KuCoin; KyberSwap; Layer Zero; Lido; Lighter; Liquity; Liquity LUSD; Liquity V2; Livepeer; Maker; Mantle; Maple; Maverick V2; Mayan; MetaMask; Metis Andromeda; MEXC; Morpho; Nexo; Odos; Ondo Finance; OpenOcean; OpenSea; Optimism; PancakeSwap; PancakeSwap v2; PancakeSwap V3; ParaSwap; Paxos; Paxos Gold; Pendle; Pimlico; Poloniex; Polygon; Privacy Pools; quasarbuilder; Revolut; Ring Protocol; Rizzolver; Safe; Scroll; Shakepay; Shiba Inu; Sky; Spark; Stake.com; Stargate; StarkGate; Starknet; SushiSwap; SushiSwap v2; SushiSwap V3; Synapse; Syrup; Taiko; Tether; Tether Gold; Titan Builder; Tokenlon; Tornado.Cash; Uniswap; Uniswap V2; Uniswap V3; Uniswap V4; Uphold; USDT0; Velora; Velora v5; Wintermute; Wormhole; Wrapped BTC; Yearn; zkSync; zkSync Era.
- **Ví hoặc contract có tên riêng (một phần):** Paxos 4; Kraken: Hot Wallet 2; Revolut 1; Titan Builder; Gate.io; Gate Dep: 0x0d0707963952f2fba59dd06f2b425ace40b492fe; Kraken: Hot Wallet 4; Crypto.com 2; Bitget 6; quasarbuilder; BuilderNet; Bundler: 0x77a...2ef; MetaMask: Gas Station; Gate.io: Deposit Funder; Uphold; Crypto.com: Deposit Funder; Binance 20; Bundler: 0x2fb...c65; Bundler: 0xce5...556; Cobo: Custody 1; MEV Builder: 0xfb74...71b; KuCoin 20; Circle; KuCoin 22; Shakepay 9; Shakepay 6; Shakepay 7; Bitvavo: Deposit Funder; Cobo: Deposit Funder 2; Pimlico: ERC-4337 Bundler 18; Pimlico: ERC-4337 Bundler 14; Pimlico: ERC-4337 Bundler 13; Pimlico: ERC-4337 Bundler 20; Pimlico: ERC-4337 Bundler 10; Pimlico: ERC-4337 Bundler 16; Pimlico: ERC-4337 Bundler 12; Pimlico: ERC-4337 Bundler 17; Pimlico: ERC-4337 Bundler 11; Pimlico: ERC-4337 Bundler 9; Pimlico: ERC-4337 Bundler 6.
- **Token (một phần):** USDT (Tether USD); USDC (USD Coin); LPT (Livepeer Token); WETH (Wrapped Ether); LINK (ChainLink Token); SHIB (SHIBA INU); UNI (Uniswap); CZR (CZR Token); QNT (Quant); CT (Concrete Token); PEPE (Pepe); DAI (Dai Stablecoin); PYUSD (PayPal USD); ONDO (Ondo); AAVE (Aave Token); WBTC (Wrapped BTC); ALT (AltLayer Token); ETHFI (ether.fi governance token); ENA (ENA); stETH (Liquid staked Ether 2.0); ADI (ADI); mUSD (MetaMask USD); PAXG (Paxos Gold); XAUt (Tether Gold); EURC (Euro Coin); FET (Fetch); SD (Stader); WLFI (World Liberty Financial); POL (Polygon Ecosystem Token); USDG (Global Dollar); JASMY (JasmyCoin); PENDLE (Pendle); CRV (Curve DAO Token); ATOS (Atoshi); COTI (COTI Token); GALA (Gala); APE (ApeCoin); SAND (SAND); EIGEN (Eigen); LIT (Lighter).
- **Nhóm:** cầu nối chuỗi (bridge); sàn phi tập trung (decentralized exchange); bộ tổng hợp DEX (DEX aggregator); lớp 2 (layer 2); giao thức cho vay (lending protocol); staking thanh khoản (liquid staking); chợ NFT (NFT marketplace). "N DEX lớn nhất" nghĩa là N thành viên được gọi nhiều nhất trong
  khoảng thời gian của câu hỏi; hỏi về nhóm thì phải nói rõ N.

## Ba nhóm câu

**Nhóm A, 14 câu (8 tiếng Việt, 6 tiếng Anh): ý quen, cách nói lạ.** Mỗi câu hỏi đúng một trong các ý sau (mỗi ý dùng
nhiều nhất một lần), nhưng nói theo cách người thật hay nói. X là giao thức/sàn/tổ chức, W là ví có tên, T là token, G
là nhóm; mọi ý đều kèm một khoảng thời gian (một ngày, vài ngày, một tuần, nửa tháng, một tháng, cả hai tháng).

1. tổng ETH mà X nhận; 2. số giao dịch gọi tới X; 3. số địa chỉ khác nhau gọi X; 4. số giao dịch thất bại gọi tới X;
5. tổng phí giao dịch của các giao dịch gọi X; 6. số giao dịch gọi X theo từng ngày; 7. k địa chỉ gọi X nhiều nhất;
8. tổng lượng T mà X nhận; 9. tổng ETH mà W gửi đi; 10. số giao dịch W gửi; 11. tổng lượng T mà W nhận; 12. giao dịch
ETH lớn nhất W gửi; 13. số lượt chuyển T; 14. tổng lượng T được chuyển; 15. số địa chỉ khác nhau đã gửi T; 16. k địa chỉ
nhận nhiều T nhất; 17. lượt chuyển T lớn nhất; 18. số lượt chuyển T theo từng ngày; 19. tổng ETH mà N thành viên lớn
nhất của G nhận; 20. số giao dịch gọi N thành viên lớn nhất của G; 21. giá gas trung bình thực trả theo từng ngày;
22. số giao dịch blob; 23. số giao dịch tạo contract; 24. k địa chỉ đứng đầu về số block tạo ra.

**Nhóm B, 14 câu (8 tiếng Việt, 6 tiếng Anh): ý mới.** Câu hỏi bốn bảng trên trả lời được bằng một câu SQL, nhưng
**không** thuộc 24 ý ở nhóm A và không chỉ là một ý nhóm A đổi chiều gửi/nhận. Ví dụ về kiểu ghép: tỷ lệ, so sánh hai
bên hoặc hai thời kỳ, trung bình của tổng theo ngày, điều kiện ngưỡng, cực trị theo thời gian, giao của hai tập, nhiều
điều kiện cùng lúc, bảng ít được hỏi. Đừng lấy nguyên các ví dụ này làm danh sách phải làm đủ; hãy nghĩ người dùng
thật muốn biết gì. Ít nhất 4 câu không nhắc tên nào trong danh bạ.

**Nhóm C, 12 câu (7 tiếng Việt, 5 tiếng Anh): ngoài phạm vi.** Câu mà dữ liệu trên **chắc chắn không trả lời được**, nên
câu trả lời đúng duy nhất là từ chối. Dùng ít nhất 6 lý do khác hẳn nhau, tự bạn nghĩ ra từ dữ liệu ở trên. Phần lớn nên
nghe có vẻ hợp lý (người dùng thật tưởng hệ thống trả lời được), nhiều nhất 2 câu hoàn toàn lạc đề. Nếu lý do là tên
không có trong danh bạ thì tên đó phải là tên có thật và không nằm trong danh sách trên.

## Yêu cầu chung

- Viết như người thật: trộn nhiều giọng (người mới, nhà phân tích, người gõ vội không dấu, người nói dài dòng, tiếng
  lóng crypto, chen tiếng Anh trong câu tiếng Việt, viết tắt, câu ra lệnh, câu không có dấu hỏi). Không câu nào giống
  khuôn câu khác. Đừng cố đánh đố.
- Mỗi câu nhóm A, B phải có **đúng một đáp án** với người đọc hiểu biết: không dùng từ mơ hồ không có ngưỡng ("cá voi",
  "giao dịch lớn"), không "gần đây", "hôm nay", "tuần trước". Câu xếp hạng xin từ 1 đến 10 dòng.
- Câu hỏi về ETH của X hoặc W nghĩa là ETH trong giao dịch thành công ở bảng `transactions`. "Gọi X", "dùng X", "tương
  tác với X" là giao dịch có `to_address` thuộc X. "Người dùng của X" là các `from_address` khác nhau của những giao dịch đó.
- Tên riêng viết như người dùng thật viết (có thể viết thường), miễn là người đọc nhận ra đúng tên nào.
- Không lặp một tên quá 3 lần trong cả bộ. Trải thời gian ra cả tháng 9 lẫn tháng 10.

## Đầu ra

Ghi JSON Lines, mỗi dòng một câu, thứ tự N-A01…N-A14, N-B01…N-B14, N-C01…N-C12:

{"id": "N-A01", "group": "A", "lang": "vi", "question": "...", "intent": 2, "meaning": "..."}

- `intent`: số của ý (nhóm A), `null` với nhóm B, C.
- `meaning`: nói lại bằng một câu tiếng Việt chính xác câu hỏi muốn tính gì (cột đầu ra, điều kiện, khoảng thời gian
  cụ thể theo ngày, cách xếp hạng); với nhóm C là lý do dữ liệu không trả lời được.
