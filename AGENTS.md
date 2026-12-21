# 拾光教研开发约定

拾光教研仅支持桌面浏览器。界面设计、开发和验收以桌面 Web 端为准，不做手机、平板适配或移动端兼容性测试。

## 按需定位，减少上下文开销

- 新对话直接从用户给出的路径、报错、页面文案或下表入口开始。默认不遍历全仓、不通读 README、设计文档或历史差异。
- 先用 `rg -n` 在相关文件中定位符号，再读命中附近的函数和对应测试。线索不足、涉及共享逻辑或用户要求全局检查时，沿调用关系扩大范围。
- 默认跳过依赖、构建产物、`data/` 和日志。排障按任务编号或时间筛选必要片段，避免输出密钥、整份资料或大段日志。
- 只讨论方案时先不改代码。验证优先用相关测试和模拟响应，涉及公共接口或跨模块改动时扩大回归范围。未经用户明确授权，不用付费模型跑测试。

## 常用入口

前端位于 `frontend/src/`，后端位于 `backend/`。按任务选读一行，文件名变化时用符号搜索核实。

| 功能 | 前端 | 后端 |
| --- | --- | --- |
| 页面路由、接口注册 | `main.tsx`、`routes.ts` | `main.py` |
| 通用生成、提示词、数据结构 | `main.tsx` | `service.py`、`models.py` |
| 商品选题、策划、制作、推广 | `Ideas.tsx`、`Workshop.tsx`、`Promotion.tsx` | `workshop.py`（`ideas`、`plan`、`write`、`task`）、`workshop_chapters.py` |
| 任务进度、重试 | `Tasks.tsx`、`workshopStream.ts` | `jobs.py`、`progress.py` |
| 规范中心、学科规则 | `Rules.tsx` | `rule_center.py`、`content_rules.py`、`chinese_workshop.py` |
| 预览、修改、模板、导出 | `Preview.tsx`、`RevisionChat.tsx`、`Templates.tsx` | `revision.py`、`templates.py`、`documents.py` |
| 商品交付、日更、课程 | `Products.tsx`、`Daily.tsx`、`Courses.tsx` | `delivery.py`、`daily.py`、`courses.py` |

根目录验证示例：`.venv/bin/python -m unittest backend.test_batches`（按需替换测试模块）、`npm --prefix frontend run build`。
