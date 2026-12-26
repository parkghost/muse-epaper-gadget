# Muse e-Paper Gadget

把電子紙開發板變成 Muse Gadget：顯示連線狀態，也能讓 Muse 傳圖片過來顯示。

**網頁安裝：<https://parkghost.github.io/muse-epaper-gadget/>**（入口頁，選擇裝置後進入安裝頁），或直接打開你的裝置的安裝頁：

| 主板 | 面板 | 安裝頁 |
|---|---|---|
| ESP32-S3-Zero | 4.2″ DEPG0420 黑白紅三色 | [安裝](https://parkghost.github.io/muse-epaper-gadget/epd42/?panel=depg0420-bwr) |
| ESP32-S3-PhotoPainter | 7.3″ E Ink Spectra 6 六色 | [安裝](https://parkghost.github.io/muse-epaper-gadget/epd73/?panel=photopainter-e6) |
| ESP32-C3 Super Mini Plus | 2.9″ WFT0290CZ10 黑白 | [安裝](https://parkghost.github.io/muse-epaper-gadget/epd29/?panel=wft0290cz10-bw) |
| ESP32-C3 Super Mini Plus | 2.9″ WFT0290CZ10 4 階灰階 | [安裝](https://parkghost.github.io/muse-epaper-gadget/epd29/?panel=wft0290cz10-gray4) |
| ESP32-C3 Super Mini Plus | 2.9″ E029A01 黑白 | [安裝](https://parkghost.github.io/muse-epaper-gadget/epd29/?panel=e029a01-bw) |

> 非官方社群版本，與 Meta 無關。韌體來自開源的
> [Muse Gadget SDK](https://github.com/meta/muse-gadget-sdk)，加上這些板子的驅動
> （[parkghost/muse-gadget-sdk](https://github.com/parkghost/muse-gadget-sdk/tree/brandon/main)）。

## 支援裝置

| 主板 | 面板 | 解析度（橫向） | PPI | 色彩與抖動 | 刷新時間 | home-network tunnel |
|---|---|---|---|---|---|---|
| Waveshare ESP32-S3-Zero | DEPG0420（4.2″） | 400×300 | 119 | 黑、白、紅三色（Floyd-Steinberg） | 完整 ~13 秒／快速 ~5 秒 | 支援（可選） |
| Waveshare ESP32-S3-PhotoPainter | E Ink Spectra 6（7.3″） | 800×480 | 127 | 黑、白、黃、紅、藍、綠六色（Floyd-Steinberg） | 完整 ~20 秒 | 支援（可選） |
| Nologo ESP32-C3 Super Mini Plus | WFT0290CZ10（2.9″） | 296×128 | 111 | 黑、白雙色（Floyd-Steinberg，不足退回 4×4 Bayer） | 完整 ~5 秒／局部 ~2 秒 | 不支援 |
| Nologo ESP32-C3 Super Mini Plus | WFT0290CZ10（2.9″） | 296×128 | 111 | 4 階灰階（Floyd-Steinberg，不足退回 4×4 Bayer） | 含快速清白／狀態局部 ~2 秒 | 不支援 |
| Nologo ESP32-C3 Super Mini Plus | E029A01（2.9″） | 296×128 | 111 | 黑、白雙色（Floyd-Steinberg，不足退回 4×4 Bayer） | 依 LUT 設定 | 不支援 |

## 硬體與接線

### 4.2″ 黑白紅三色

**主板**

| 主板 | 規格 | 備註 |
|---|---|---|
| [Waveshare ESP32-S3-Zero](https://www.waveshare.com/esp32-s3-zero.htm) | ESP32-S3FH4R2：4 MB flash、2 MB PSRAM | — |

**面板**

| 面板 | 規格 | 控制器 | 備註 |
|---|---|---|---|
| DKE DEPG0420 | 4.2 吋 400×300 黑白紅三色 | SSD1683 | 相容 GDEY042Z98 |

<details>
<summary>接線（v1）</summary>

| 電子紙 | ESP32-S3-Zero |
|---|---|
| SCK / CLK | GPIO12 |
| SDA / MOSI / DIN | GPIO11 |
| CS | GPIO8 |
| DC | GPIO9 |
| RES / RST | GPIO10 |
| BUSY | GPIO7 |
| VCC | 3V3 |
| GND | GND |

</details>

### 7.3″ 六色

[Waveshare ESP32-S3-PhotoPainter](https://docs.waveshare.net/ESP32-S3-PhotoPainter/) 是主板（ESP32-S3-WROOM-1-N16R8：16 MB flash、8 MB PSRAM）和 7.3 吋 800×480 E Ink Spectra 6 面板裝在一起的成品，不用接線。V1 和 V2.0 主板的腳位相同，用同一份韌體。

請一直接著 USB 供電：韌體不會休眠，也不會讀取電量。麥克風、喇叭、SD 卡、RTC 和溫濕度感測器都不會用到。

<details>
<summary>內部腳位</summary>

| 功能 | GPIO |
|---|---|
| 電子紙 SCK／MOSI | GPIO10／GPIO11 |
| 電子紙 CS／DC | GPIO9／GPIO8 |
| 電子紙 RST／BUSY | GPIO12／GPIO13 |
| PMIC（AXP2101 或 TG28，0x34）SDA／SCL | GPIO47／GPIO48 |
| BOOT | GPIO0 |

電子紙的電源來自 PMIC 的 ALDO4，韌體開機時會設為 3.3 V 並開啟。

</details>

### 2.9″ 黑白／4 階灰階

**主板**

| 主板 | 規格 | 備註 |
|---|---|---|
| [Nologo ESP32-C3 Super Mini Plus](https://www.nologo.tech/product/esp32/esp32c3/esp32c3supermini/esp32C3SuperMini.html) | ESP32-C3：4 MB flash | 不支援 home-network tunnel |

**面板**

| 面板 | 規格 | 控制器 | 備註 |
|---|---|---|---|
| WFT0290CZ10 | 2.9 吋 296×128 黑白／4 階灰階 | UC8151D | 相容 GDEW029T5D |
| E029A01 | 2.9 吋 296×128 黑白雙色 | SSD1608 | 相容 GDEH029A1 |

<details>
<summary>接線（v1）</summary>

| 電子紙 | ESP32-C3 Super Mini Plus |
|---|---|
| SCK / CLK | GPIO6 |
| SDA / MOSI / DIN | GPIO7 |
| CS | GPIO10 |
| DC | GPIO3 |
| RES / RST | GPIO4 |
| BUSY | GPIO20 |
| VCC | 3V3 |
| GND | GND |

</details>

## 安裝

**安裝前準備**

- 桌機或筆電，瀏覽器用 Chrome 或 Edge（手機和平板無法安裝）。
- 能傳資料的 USB-C 線，只能充電的線無法安裝。
- Muse 帳號，用來取得 SDK token。
- 裝好並登入 Muse app 的手機，藍牙要打開。
- 2.4 GHz Wi-Fi 的名稱和密碼（這些板子不支援 5 GHz）。

只是更新韌體的話，準備電腦和 USB 線就好。

**步驟**

1. 到 [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens)（Account > SDK tokens）取得你的 SDK token。
2. 用桌機的 Chrome 或 Edge 從上方表格打開你的裝置的安裝頁，以 USB 接上板子。找不到裝置時，按住 **BOOT** 再插上 USB。
3. 填入 SDK token，確認頁面顯示的裝置與面板正確（支援 home-network tunnel 的板子會出現勾選框），按 **連接並安裝**。完成後網頁會寫入 token 並重開機。
4. 在 Muse app 的「設定 → 裝置」頁面，打開最下方 **開發人員模式 → 允許社群裝置**（沒開的話找不到這台裝置）。社群裝置未經 Meta 驗證，可以取得你 agent 的完整使用權限。
5. 板子保持接在電腦上，在網頁「連上 Muse」區塊按 **連接裝置**（PhotoPainter 不用這一步）。
6. 在 Muse app「設定 → 裝置」按右上角 **+** 新增裝置，選擇 `MuseGadget-Disp-XXXXXX`。電子紙顯示 `Confirm on the web page` 後，在網頁按 **確認配對**，再到 app 設定 Wi-Fi。PhotoPainter 改為在 60 秒內按一下背面的 **BOOT**，不用等電子紙刷新。
7. 完成後就可以請 Muse 傳圖片到電子紙上。

公開的燒錄檔不含任何 SDK token，token 只會經 USB 寫進你自己的裝置，並保存在 NVS 裡。

<details>
<summary>用 esptool 手動燒錄</summary>

每個 [release](https://github.com/parkghost/muse-epaper-gadget/releases) 都附有燒錄檔 zip。解壓後：

```sh
# ESP32-S3-Zero + DEPG0420、ESP32-S3-PhotoPainter
python -m esptool --chip esp32s3 -b 460800 write-flash @flash_args

# ESP32-C3 Super Mini Plus + WFT0290CZ10 / E029A01
python -m esptool --chip esp32c3 -b 460800 write-flash @flash_args
```

手動燒錄後，token 要另外寫入：用安裝網頁的 **已經安裝過？送出 token 或檢查版本** 即可。

</details>

## 使用說明

- **待機與刷新**：開機後顯示 agent 名稱、狀態動畫與連線狀態；狀態畫面會使用局刷／快刷（連續 10 次後補一次全刷清殘影；7.3″ 六色面板只有全刷），Muse 傳來的圖片則一律全刷，刷新時閃爍屬於正常現象。各面板解析度與刷新時間見上方「支援裝置」表格。
- **確認配對**：PhotoPainter 直接按背面的 BOOT。其他板子的 BOOT 鍵裝進外殼後不易按到，韌體預設開啟 `CONFIG_HOMEHUB_PAIR_CONFIRM_USB`，改由安裝網頁經 USB 送出確認（拆殼按 BOOT 也可）。USB 確認只在等待確認時有效；平時建議拔掉 USB 線。
- **更換 Wi-Fi／重置**：接上 USB 到安裝網頁的「維護」區塊按 **重置配對／Wi-Fi**（或對序列埠送 `>setup.reset`）；PhotoPainter 則按住 BOOT 5 秒。會清除配對與 Wi-Fi 設定，並**保留 SDK token**；重開機後回到藍牙廣播即可重新配對。
- **家庭網路通道（home-network tunnel）**：預設關閉（Muse 只能傳畫面，碰不到你家的區網）。支援的板子（S3-Zero、PhotoPainter）在安裝網頁可勾選開啟，讓 Muse 透過這台裝置存取區網與網際網路；建議放在訪客網路或隔離的 VLAN。
- **更新**：不支援無線更新（4 MB flash 的板子只放得下一個 app，PhotoPainter 的韌體則沒有開啟這項功能）。回到安裝網頁重新安裝即可，配對、Wi-Fi 設定和 token 都會保留（不要勾選「Erase device」）。
- **清除裝置（Erase device）**：安裝時會詢問，預設不勾，更新時也不需要。只有這些情況才勾：板子之前裝過別的韌體（包含 PhotoPainter 的原廠韌體）、重新安裝後仍不正常，或要把裝置送人（重置配對會保留 SDK token，清除才會刪掉）。清除後，配對、Wi-Fi 設定和 token 都會刪除，需要重新送出 token 並配對。

## 開發

韌體原始碼在 `sdk/` submodule（ESP-IDF v6.0.3）。`tools/build.sh` 會建置 `boards.json` 列出的板子，把韌體和 SDK 內附的 web flasher 打包成 `dist/installer.zip`，再組出 `site/`：入口頁，加上 `pages.json` 列出的各裝置安裝頁：

```sh
git clone --recurse-submodules https://github.com/parkghost/muse-epaper-gadget.git
cd muse-epaper-gadget

# 建置全部板子並組出 site/
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/project -w /project espressif/idf:v6.0.3 \
  bash -c 'git config --global --add safe.directory "*"; . $IDF_PATH/export.sh >/dev/null; tools/build.sh'

# 只建置單一板子
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/project -w /project espressif/idf:v6.0.3 \
  bash -c 'git config --global --add safe.directory "*"; . $IDF_PATH/export.sh >/dev/null; tools/build.sh --board nologo-c3-super-mini-plus-gdew029t5d'
```

安裝頁網址是 `<pages.json 的 path>/?panel=<boards.json 的 panel_key>`。`panel_key` 用面板型號加色彩模式命名；沒帶 `?panel=` 而該頁有多種面板時，會顯示面板選單。這些網址會做成短址發給使用者，發佈後請勿改名。新增面板時，在 `boards.json` 加一筆，把 `board` 加進 `pages.json` 對應的頁面，並在 `page/before.html` 的入口頁卡片加上連結。

只改網頁時不用建置韌體，直接用最新 release 的韌體組出 `site/`（需要 [gh](https://cli.github.com/)）：

```sh
tools/build.sh --fetch      # 下載最新 release 的 installer.zip；加上版本號可指定 release，包含草稿
tools/build.sh --assemble
python3 -m http.server -d site 8000   # http://localhost:8000/ 也能用 USB 安裝
```

### 發佈

網頁和韌體分開發佈，安裝頁一律使用標示為 Latest 的 release：

- **網頁**：推送 `page/`、`pages.json`、`boards.json` 或 `tools/` 到 `main`，`page.yml` 會用最新 release 的韌體組出網頁並部署，不建置韌體。
- **韌體**：推送 `sdk`、`boards.json` 或 `config/` 到 `main`，`firmware.yml` 只會建置並保留 artifact，使用者不會裝到。要給使用者時才發佈 release：

  1. 推送版本 tag（`X.Y.Z`，不加 `v`）：`git tag 1.1.0 && git push origin 1.1.0`。CI 會建置韌體，附在草稿 release 上。
  2. 用上面的 `--fetch 1.1.0` 和 `--assemble` 在本地打開安裝頁，實機測試草稿裡的韌體。
  3. 寫好 release notes 再發佈，網頁會自動換成新韌體：`gh release edit 1.1.0 --draft=false --latest --notes-file notes.md`。

- **退回舊版**：把舊的 release 標為 Latest，再重新部署網頁：`gh release edit 1.0.0 --latest && gh workflow run page.yml`。

在 `boards.json` 和 `pages.json` 新增面板後，要等含有該面板韌體的 release 發佈，網頁才能部署；在那之前推送到 `main` 只會略過部署並留下提示（不算失敗），線上的網頁維持不變；release 發佈後會自動部署。

## 授權

Apache License 2.0。網頁燒錄程式來自 Muse Gadget SDK 的 `web-flasher/`，其中的 ESP Web Tools 及 esptool flasher stub 沿用各自的授權（見網站 `vendor/esp-web-tools/`）。
