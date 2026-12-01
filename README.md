# 每周文献速递 · 本地便携版

每周自动去 PubMed 检索 **Cell / Nature / Science 及其子刊** 里命中你关键词的新文章，
把标题、作者、DOI 和 PubMed 链接整理成一封邮件，发到你的邮箱。

特点：

- **不依赖 GitHub**，所有东西都在你自己的电脑上
- 第一次使用有**配置向导**，按提示填邮箱和关键词即可
- 内置**配置编辑器**：随时改期刊范围、关键词、收件人、定时时间
- 支持 Windows 定时任务，每周一早上自动跑
- 只依赖 Python 和 `requests`，数据和授权码都保存在本地

## 下载

- **打包版（推荐）**：[GitHub Releases](https://github.com/luoxiaomo2001/paper-digest-portable/releases) 下载 zip，解压即用
- **源码**：页面右上角 `Code` → `Download ZIP`，或
  `git clone https://github.com/luoxiaomo2001/paper-digest-portable.git`

---

## 一、5 分钟上手（Windows）

### 1. 安装 Python（只需一次）

1. 打开 <https://www.python.org/downloads/> 下载 Python **3.11 或更高版本**。
2. 安装时**务必勾选** `Add python.exe to PATH`，然后一路下一步。
3. 装完后按 `Win + R`，输入 `cmd` 回车，在黑窗口里输入：

   ```bat
   python --version
   ```

   能显示 `Python 3.11.x` 或更高版本就说明装好了。

### 2. 放到电脑上

把整个 `paper-digest-portable` 文件夹解压/复制到任意位置，例如 `D:\paper-digest`。
建议路径里不要有特殊符号，中文路径一般也可以。

> 这个文件夹就是全部程序。以后想换电脑，把整个文件夹复制过去即可，
> 包括已经配置好的 `config.toml` 和 `secrets.toml`。

### 3. 运行配置向导

双击 **`setup.bat`**，按提示完成 4 组问题：

| 步骤 | 要填什么 | 说明 |
|---|---|---|
| 1/4 | SMTP 服务器、端口、发件邮箱、授权码 | 默认是 163 邮箱；授权码不是登录密码，见下文 |
| 2/4 | 收件邮箱 | 可以填多个，用英文逗号分隔；默认填发件邮箱自己 |
| 3/4 | 订阅名、关键词、回看天数 | 关键词要用英文，每行一个；输完直接回车 |
| 4/4 | 邮件标题前缀 | 默认 `[文献速递]`，直接回车即可 |

向导结束时可以先试运行一次（只抓取、不发信），再发一封测试邮件。

看到测试邮件就说明全部配置成功。

### 4. 正式跑一次

双击 **`run.bat`**，抓取最近一周的文章并发送。窗口里会显示命中多少篇。

### 5. 设置每周自动发送（可选）

双击 **`install_schedule.bat`**，会在 Windows「任务计划程序」里创建一个任务：

- 每周一 **09:00** 自动运行
- 当时电脑没开机也没关系，开机后会补跑
- 需要 Windows 处于登录状态（锁屏可以，注销/关机不行）
- 运行日志写在文件夹里的 `digest.log`

不想要了：双击 `uninstall_schedule.bat`，或在「任务计划程序」里删除 `PaperDigestWeekly`。

### 6. 以后修改配置

双击 **`edit.bat`**，按菜单修改，改完自动保存，下次运行生效：

```
1. 修改期刊范围        默认全套 / 只要三大刊 / 只要 Cell 系 / Nature 系 / Science 系 / 自定义
2. 修改关键词          重新输入、追加、删除
3. 修改收件人
4. 修改定时时间        选星期几（可多选）+ 24 小时制时间
5. 修改发件邮箱/授权码
6. 查看当前配置
```

定时时间改成其他日子/时间时，会直接更新 Windows 计划任务，不需要重新安装。

---

## 二、怎么拿邮箱授权码

授权码只用于程序登录邮箱发信，**不是你的邮箱登录密码**。

### 163 邮箱（默认）

1. 登录 <https://mail.163.com>
2. 设置 → POP3/SMTP/IMAP
3. 开启 **SMTP 服务**，按提示验证手机，得到 16 位授权码
4. 向导里 SMTP 服务器填 `smtp.163.com`，端口 `465`

### QQ 邮箱

1. 登录 QQ 邮箱 → 设置 → 账户
2. 开启 **POP3/SMTP 服务**，得到授权码
3. 服务器填 `smtp.qq.com`，端口 `465`

### Gmail

1. 需要先在 Google 账户里开启两步验证
2. 生成「应用专用密码」
3. 服务器填 `smtp.gmail.com`，端口 `465`

### Outlook / 学校邮箱

服务器 `smtp.office365.com`，端口 `587`。
如果学校/公司邮箱要求专用客户端密码，按管理员说明获取。

---

## 三、日常使用

### 修改配置（推荐用 edit.bat）

双击 **`edit.bat`**，用菜单改期刊、关键词、收件人、定时时间、发件邮箱，改完自动保存。

### 手动编辑 config.toml（高级）

也可以用记事本打开 **`config.toml`**，找到 `[[subscriptions]]` 那一段：

```toml
[[subscriptions]]
name = "me"
recipients = ["you@163.com"]
keywords = [
  "matrix stiffness",
  "mechanotransduction",
]
```

- `keywords`：英文关键词，命中任一即推送。带方括号的条目（如 `cancer[tiab]`）会按 PubMed 语法原样传入。
- `recipients`：收件邮箱，可多个。
- 想再给同事一份：复制整段 `[[subscriptions]]`，改 `name`、`recipients`、`keywords`。每个人的关键词互不影响。
- 只想看部分期刊、或回看更久：在订阅里加 `journals = [...]`、`lookback_days = 14` 等覆盖项。

改完保存，下次运行生效。想立刻验证：

```bat
run.bat --dry-run --only me
```

### 常用命令

在文件夹里打开命令行（地址栏输入 `cmd` 回车）：

```bat
python digest.py                 # 抓取并发送
python digest.py --dry-run       # 只抓取，不发信，屏幕上看结果
python digest.py --test-mail     # 发一封配置测试邮件
python digest.py --days 14       # 这次回看 14 天
python digest.py --only me       # 只跑某个订阅
```

### 邮件太多 / 太少

- 太多：减少关键词，或把 `max_results` 调小；也可以在 `config.toml` 把 `keyword_mode = "any"` 改成 `"all"`（必须同时命中所有关键词）。
- 太少：关键词用更宽的词，或把 `lookback_days` 调大。

---

## 四、文件说明

| 文件 | 作用 |
|---|---|
| `setup.bat` / `setup.py` | 首次配置向导 |
| `edit.bat` / `edit.py` | 配置编辑器：改期刊、关键词、收件人、定时时间 |
| `config.toml` | 你的关键词、期刊、收件人（向导生成） |
| `secrets.toml` | 发件邮箱和授权码（**私密，别外传**） |
| `digest.py` | 主程序 |
| `run.bat` | 立即运行一次 |
| `install_schedule.bat` | 创建每周一自动任务 |
| `uninstall_schedule.bat` | 删除自动任务 |
| `digest.log` | 定时运行的日志 |
| `config.example.toml` | 配置模板（手动配置时参考） |
| `LICENSE` | MIT 开源协议 |

---

## 五、常见问题

**提示「未检测到 Python」**
没装 Python，或安装时没勾选 `Add python.exe to PATH`。重装 Python 并勾选该项，然后重开窗口。

**发信报错 535 / 认证失败**
`secrets.toml` 里填的是邮箱登录密码，不是授权码。重新运行 `setup.bat`，填邮箱设置里生成的授权码。QQ/163 需先在网页邮箱开启 SMTP 服务。

**收不到邮件**
先看窗口/`digest.log` 有没有「已发送」；再到垃圾箱找，把发件人加入白名单。163 发到 QQ、公司邮箱时偶尔会被拦截。

**某周 0 篇**
会照常发一封「本周没有命中」的邮件，说明程序正常，只是这周没有相关文章。可放宽关键词或加大回看天数。

**定时任务没执行**
确认 `install_schedule.bat` 运行成功；打开「任务计划程序」查看 `PaperDigestWeekly` 的上次运行结果。电脑关机/睡眠时不会跑，开机后会补跑。

**用 edit.bat 修改后，config.toml 里的注释没了**
编辑器会重新生成配置文件，旧文件自动备份为 `config.toml.bak`。只改关键词/期刊/收件人时用编辑器即可，不需要注释。

**换了电脑**
把整个文件夹复制过去，重新安装 Python 和依赖（双击 `setup.bat` 会检测已存在的配置，选择不覆盖即可），再重新 `install_schedule.bat`。

**授权码泄露了**
到邮箱设置里重置 SMTP 授权码，再重新运行 `setup.bat` 更新 `secrets.toml`。

---

## 六、卸载

### Windows

1. **先删定时任务**：双击 `uninstall_schedule.bat`。
   如果文件已丢失，可以打开「任务计划程序」删除 `PaperDigestWeekly`，或命令行执行：

   ```bat
   schtasks /Delete /TN "PaperDigestWeekly" /F
   ```

2. **删除整个文件夹**：`config.toml`、`secrets.toml`、日志都在里面。删除后建议清空回收站，避免授权码文件残留。

3. **可选清理**：
   - 只想清掉授权码：删除 `secrets.toml` 即可；担心泄露可到邮箱设置里重置 SMTP 授权码。
   - 如果 Python 只为这个工具安装，可在「设置 → 应用」里卸载 Python。
   - `requests` 是 Python 公共库，其他项目可能也在用，通常不用卸载。

> 本工具不会写注册表或开机启动项。删掉计划任务和文件夹就算卸载干净。

### macOS / Linux

先运行 `crontab -e` 删除对应的定时行，再删除整个文件夹即可。

### GitHub 上的仓库

只是不再使用的话，**不需要动 GitHub**，删除本地文件夹即可。如果你 fork 了本仓库并想彻底删除，可在仓库 Settings → Danger Zone → Delete this repository（不可恢复）。

---

## 七、macOS / Linux

```bash
python3 -m pip install -r requirements.txt
python3 setup.py          # 同样有配置向导
python3 digest.py         # 运行
```

定时可以用 cron（`crontab -e`），例如每周一 09:00：

```cron
0 9 * * 1 cd /path/to/paper-digest-portable && python3 digest.py >> digest.log 2>&1
```
