
# VetCare AI

**AI-Powered Veterinary Inventory Management System**

VetCare AI is a veterinary clinic inventory management system built with Python, Streamlit, and SQLite.

It helps veterinary clinics manage medicine information, batch inventory, stock movements, expiry alerts, and operational records.

The project focuses on inventory accuracy, traceability, and practical workflow automation.

## 1. Project Background

Veterinary clinics need to manage medicines with different batches, quantities, and expiration dates.

Manual inventory management can lead to:
- Medicine expiration risks
- Inventory discrepancies
- Difficult stock movement tracking
- Inefficient inventory operations

VetCare AI aims to improve these workflows through a lightweight management system.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Streamlit | Web application interface |
| SQLite | Relational database |
| Pandas | Data processing |
| OpenPyXL | Excel report generation |
| Pytest | Automated testing |
| DeepSeek API | Optional AI assistant integration |

## 3. Core Features

### 驱虫套餐管理

登录后在左侧选择「驱虫套餐管理」。优先匹配完整电话，未精确命中时按部分数字查询，核对套餐编号、宠物与品牌后进入独立详情。返回列表保留查询，退出登录清除模块状态。一个手机号可关联多个套餐。

- 北京时间计算效期。剩余 0–31 天标红，到期日可用。已过期或已用完禁止登记。剩余次数为 0 时只显示已用完，不计入临期或过期，Excel 也停止标红。列表和详情在每次交互时按北京时间计算，停留时每分钟检查是否跨日。
- 确认一次扣 1 次。SQLite 写锁、版本校验和条件更新保证扣减、流水和审计同时提交。遇到其他人先修改时须刷新核对。套餐与药品库存及 FEFO 独立。
- 基础编辑不改次数。撤销单笔使用、纠正余额、逻辑删除均需说明原因并确认。点击「删除套餐」只进入核对区，须填写原因并点击「确认删除」，回车无效。取消不写库。删除后不出现在普通检索和导出中，保留时间、人员、原因及历史流水。
- 初始化按需增加 `deworming_packages`、`deworming_usage_logs`、`deworming_audit` 和索引。套餐审计与库存审计分开保存。原有整库备份可包含新表，恢复前应关闭其他数据库连接。
- 展开「Excel 批量导入」下载模板，填写首表七列。电话列用文本保留前导零，日期建议 YYYY-MM-DD，未到店可留空到店时间。剩余次数是导入基准，已有时间仅作参考，不补造历史。支持 Excel 日期及年/月/日文本。每份最多 3 MB、2,000 行数据，解压后最多 16 MB、200 个归档项。
- 预览后确认导入。七项相同的记录禁止重复导入。同电话、宠物、品牌和效期的相似记录需确认。完全相同的合法独立套餐请用「新增套餐」逐笔登记。错误会使整批回滚。
- 全部、查询和单套餐导出均包含套餐编号及独立历史表。效期条件格式依赖 Excel 的 TODAY() 和本机日期。Excel 仅用于交换数据，完整恢复请使用数据库备份。
- 公开演示仅填写虚构数据。演示使用独立的 `vetcare_demo.db`，禁用备份恢复，云端重启可能重置数据。仅当演示套餐表为空时，按初始化日生成 5 条虚构套餐，已有记录（含逻辑删除）时不重复填充。启动入口仍为 `streamlit run app.py`。

使用临时数据库和 Streamlit AppTest 验证模块，运行 `python -m pytest -q tests/test_deworming.py`。完整回归运行 `python -m pytest -q tests`。

### Medicine Management
- Add, edit, and delete medicine records
- Manage medicine categories and specifications
- Configure minimum stock thresholds

### Inventory Management
- Medicine stock-in and stock-out
- Batch-level inventory tracking
- Inventory quantity validation
- Stock movement records

### FEFO Inventory Allocation

Implements the FEFO (First Expired, First Out) principle.

The system prioritizes eligible batches with the earliest expiration dates when processing stock-out operations.

### Inventory Reversal
- Reverse individual stock-in records
- Reverse individual stock-out records
- Reverse grouped FEFO operations
- Prevent duplicate reversals
- Preserve original inventory records

### Expiry and Low-stock Alerts
- Expired medicine alerts
- Upcoming expiration alerts
- Low-stock alerts

### Operational Audit
- Staff operation records
- Inventory operation tracking
- Reversal history

### Reports and Export
- Export inventory reports to Excel
- Generate multi-sheet workbooks

### AI Assistant (Optional)
- DeepSeek API integration
- Environment-variable-based API configuration
- AI assistance for veterinary inventory questions

The AI feature requires a separately configured API key.

## 4. Project Structure

```text
vetcare_ai/
├── app.py
├── database/
│   ├── db.py
│   └── demo_data.py
├── pages/
│   ├── alerts.py
│   ├── assistant.py
│   ├── dashboard.py
│   ├── inventory.py
│   ├── login.py
│   ├── medicine.py
│   ├── operation_logs.py
│   ├── reports.py
│   └── staff.py
├── services/
│   ├── alert_service.py
│   ├── assistant_service.py
│   ├── auth_service.py
│   ├── dashboard_service.py
│   ├── inventory_service.py
│   ├── medicine_service.py
│   └── ...
├── tests/
├── requirements.txt
├── .env.example
└── .gitignore
```

## 5. Installation

### Requirements

- Python 3.12+
- Git

### Clone the repository

```bash
git clone https://github.com/aynuechn/vetcare-ai.git
cd vetcare-ai
```

### Create a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
pip install -r requirements.txt
```

### Configure environment variables

Copy `.env.example` to `.env` and configure your own API key if AI chat is required.

```text
DEEPSEEK_API_KEY=your_api_key
DEEPSEEK_MODEL=deepseek-flash
```

The DeepSeek integration is optional.

### Run the application

```powershell
streamlit run app.py
```

## 6. Automated Testing

The project includes pytest test suites covering:

- Database initialization
- Medicine management
- Inventory operations
- Inventory concurrency
- Inventory safety
- FEFO stock allocation and reversal
- Expiry and low-stock alerts
- Dashboard metrics
- Excel export
- Authentication
- Staff management
- Operation audit logs
- Backup and restore

Run tests with:

```powershell
python -m pytest -q tests
```

## 7. Inventory Design Highlights

### FEFO Strategy

The system selects eligible inventory batches according to expiration date.

### Transaction Safety

Inventory changes use database transactions to help prevent inconsistent stock quantities.

### Reversal Traceability

Original inventory logs are preserved. Reversal actions generate corresponding records rather than deleting historical records.

## 8. Future Improvements

- Online deployment
- More comprehensive role-based permissions
- Improved AI assistant capabilities
- Inventory visualization
- Enhanced automated testing
- Multi-clinic support

## 9. Project Status

This project is under active development.

The repository will be updated as development, testing, and deployment progress.

## 10. Author

GitHub: https://github.com/aynuechn
