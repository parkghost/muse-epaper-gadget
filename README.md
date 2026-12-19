# Muse e-Paper Gadget

把 Waveshare ESP32-S3-Zero 接上 DKE DEPG0420 4.2 吋黑白紅三色電子紙，變成 Muse Gadget：
顯示連線狀態，也能讓 Muse 傳圖片過來顯示。

**網頁安裝：<https://parkghost.github.io/muse-epaper-gadget/>**

> 非官方社群版本，與 Meta 無關。韌體來自開源的
> [Muse Gadget SDK](https://github.com/meta/muse-gadget-sdk)，加上這塊板子的驅動
> （[parkghost/muse-gadget-sdk](https://github.com/parkghost/muse-gadget-sdk/tree/feat/waveshare-s3-zero-depg0420)）。

## 硬體

| 零件 | 說明 |
|---|---|
| [Waveshare ESP32-S3-Zero](https://www.waveshare.com/wiki/ESP32-S3-Zero) | ESP32-S3FH4R2：4 MB flash、2 MB PSRAM、原生 USB |
| DKE DEPG0420 | 4.2 吋 400×300 黑白紅三色電子紙，SSD1683 控制器（與 Good Display GDEY042Z98 相容） |

### 接線（v1）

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

## 安裝

1. 到 [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens)（Account > SDK tokens）取得你的 SDK token。
2. 用桌機的 Chrome 或 Edge 打開[安裝網頁](https://parkghost.github.io/muse-epaper-gadget/)，以 USB 接上板子。
   找不到裝置時，按住 **BOOT** 再插上 USB。
3. 填入 SDK token，按 **連接並安裝**。安裝完成後網頁會把 token 寫進裝置，裝置會重新開機。
4. 在 Muse app 的「設定 → 裝置」頁面，打開最下方 **開發人員模式 → 允許社群裝置**（沒開的話找不到這台裝置）。
   社群裝置未經 Meta 驗證，可以取得你 agent 的完整使用權限。
5. 板子保持接在電腦上，在網頁「連上 Muse」區塊按 **連接裝置**。
6. 在 Muse app「設定 → 裝置」按右上角 **+** 新增裝置，選擇 `MuseGadget-Disp-XXXXXX`。電子紙顯示 `Confirm on the web page` 後，在網頁按 **確認配對**，再到 app 設定 Wi-Fi。
   BOOT 鍵裝進外殼後就按不到，所以韌體開啟了 `CONFIG_HOMEHUB_PAIR_CONFIRM_USB`，改由 USB 送出確認；拆開外殼按 BOOT 也可以確認。
7. 完成後就可以請 Muse 傳圖片到電子紙上。

公開的燒錄檔不含任何 SDK token，token 只會經 USB 寫進你自己的裝置，並保存在裝置的 NVS 裡。

### 用 esptool 手動燒錄

每個 [release](https://github.com/parkghost/muse-epaper-gadget/releases) 都附有燒錄檔 zip。解壓後：

```sh
python -m esptool --chip esp32s3 -b 460800 write-flash @flash_args
```

手動燒錄後，token 要另外寫入：用安裝網頁的 **已經安裝過？送出 token 或檢查版本** 即可。

## 使用說明

- **畫面**：橫向 400×300，顯示 agent 名稱、狀態動畫和目前的連線狀態。
- **圖片**：Muse 傳來的圖片會被抖動成黑、白、紅三色；照片會有顆粒感，文字和純色圖案最清楚。
- **刷新**：完整刷新約 13 秒，狀態更新的快速刷新約 5 秒。刷新時畫面會閃爍，這是正常現象。
- **確認配對**：用安裝網頁經 USB 確認，或按 BOOT。USB 確認的作用和按 BOOT 相同，只在裝置正在等待確認時有效。不使用時建議拔掉 USB 線，避免接著的電腦替你沒發起的配對按下確認。
- **家庭網路通道**：安裝網頁有兩個版本可選。
  - **no home-network tunnel**（建議）：Muse 只能傳畫面給它，無法透過它連進你家的區網。
  - **with home-network tunnel**：Muse 可以透過它存取家裡區網的裝置和網際網路（例如用社群 skill 控制燈、喇叭、電視）。這等於給雲端的 Muse 一條進你家網路的通道，建議把裝置放在訪客網路或隔離的 VLAN，只開放需要控制的裝置。
- **更新**：4 MB flash 只放得下一個 app，不支援無線更新。要更新時回到安裝網頁重新安裝，配對、Wi-Fi 設定和 token 都會保留。

## 開發

韌體原始碼在 `sdk/` submodule（ESP-IDF v6.0.3）。`tools/build.sh` 會建置 `boards.json` 列出的板子，
再用 SDK 內附的 web flasher 組出 `site/`。

```sh
git clone --recurse-submodules https://github.com/parkghost/muse-epaper-gadget.git
cd muse-epaper-gadget
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/project -w /project espressif/idf:v6.0.3 \
  bash -c 'git config --global --add safe.directory "*"; . $IDF_PATH/export.sh >/dev/null; tools/build.sh'
```

推送到 `main` 時，GitHub Actions 會建置並部署網頁；發佈 release 時，還會把燒錄檔 zip 附加到該 release。

## 授權

Apache License 2.0。網頁燒錄程式來自 Muse Gadget SDK 的 `web-flasher/`，其中的 ESP Web Tools 及 esptool flasher stub
沿用各自的授權（見網站 `vendor/esp-web-tools/`）。
