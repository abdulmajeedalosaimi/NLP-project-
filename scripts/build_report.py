"""Build a dated, separate submission folder from the local experimental runs.
Run from the repository root with Python 3.13. No publish, delete or account actions.
"""
import csv, hashlib, json, os, re, shutil, statistics, subprocess, sys, zipfile
from datetime import datetime
from pathlib import Path

here=Path.cwd()
if (here/"project/data/golden.jsonl").is_file():
    here=here/"project"
if not (here/"data/golden.jsonl").is_file():
    raise SystemExit("Open a terminal in the project folder first.")
os.chdir(here)
media=here.parent/"work/media"
cuda=here.parent/"work/torch13"
if media.is_dir():
    sys.path.insert(0,str(media))
if cuda.is_dir():
    os.environ["PYTHONPATH"]=str(cuda)+os.pathsep+os.environ.get("PYTHONPATH","")
os.environ["PYTHONUTF8"]="1"
sys.path.insert(0,str(here))
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from bidi.algorithm import get_display
import arabic_reshaper


REPO="https://github.com/abdulmajeedalosaimi/NLP-project-"
HUB="https://huggingface.co/arabic-nlp-project-team/arabic-service-assistant-private"
RELEASE=os.environ.get("NLP_REPORT_HUB","https://huggingface.co/arabic-nlp-project-team/arabic-passport-qwen3-1.7b-lora")
HASHES={
  "adapter_model.safetensors": "fe96b712885fda6f77e824612fdb82a5bff53d7dd5ca20433d9b70a30771a587",
  "base-Q4_K_M.gguf": "f861f1d3cd3640417bf8ed09363a598393ab43b0b795a4a3a4295f4a9f50f8da",
  "fine-tuned-Q4_K_M.gguf": "358babb480b2b2e1f739f88d25bb29324afe1c81cc1aaaf39d605591707e81dd",
  "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
}
SOURCE={
  "scripts/fetch_models.py": "\"\"\"Fetch only the requested exports and verify their hashes, or use local copies.\"\"\"\nimport argparse\nimport hashlib\nimport os\nfrom pathlib import Path\nimport shutil\nimport urllib.request\nimport urllib.error\n\nHASHES={\n    \"adapter_model.safetensors\": \"fe96b712885fda6f77e824612fdb82a5bff53d7dd5ca20433d9b70a30771a587\",\n    \"base-Q4_K_M.gguf\": \"f861f1d3cd3640417bf8ed09363a598393ab43b0b795a4a3a4295f4a9f50f8da\",\n    \"fine-tuned-Q4_K_M.gguf\": \"358babb480b2b2e1f739f88d25bb29324afe1c81cc1aaaf39d605591707e81dd\",\n    \"tokenizer.json\": \"aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4\"\n}\nRUN=\"https://huggingface.co/arabic-nlp-project-team/arabic-service-assistant-private/resolve/0b978b8bb6e3dc2ac3587157073af6c8439e1158/runs/20261213-100505-356e207b/\"\nTOK=\"https://huggingface.co/Qwen/Qwen3-1.7B/resolve/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/tokenizer.json\"\n\ndef verify(path):\n    with path.open(\"rb\") as f:\n        return hashlib.file_digest(f,\"sha256\").hexdigest()\n\ndef main():\n    p=argparse.ArgumentParser()\n    p.add_argument(\"--both\",action=\"store_true\",help=\"Fetch the baseline too\")\n    p.add_argument(\"--source\",type=Path,help=\"Prefer matching files in a local directory\")\n    opts=p.parse_args()\n    files=[\"tokenizer.json\",\"fine-tuned-Q4_K_M.gguf\"]\n    if opts.both: files.append(\"base-Q4_K_M.gguf\")\n    Path(\"models\").mkdir(exist_ok=True)\n    for name in files:\n        dst=Path(\"models\")/name\n        if not dst.exists():\n            tmp=dst.with_suffix(\".partial\")\n            if opts.source and (opts.source/name).is_file():\n                shutil.copyfile(opts.source/name,tmp)\n            else:\n                url=TOK if name==\"tokenizer.json\" else RUN+\"exports/\"+name\n                req=urllib.request.Request(url)\n                if url!=TOK and os.getenv(\"HF_TOKEN\"):\n                    req.add_unredirected_header(\"Authorization\",\"Bearer \"+os.environ[\"HF_TOKEN\"])\n                try:\n                    with urllib.request.urlopen(req,timeout=120) as src,tmp.open(\"wb\") as f:\n                        shutil.copyfileobj(src,f)\n                except urllib.error.HTTPError as e:\n                    raise SystemExit(f\"HTTP {e.code} for {name}. Use authorized local files with --source or a scoped read token.\") from None\n            if verify(tmp)!=HASHES[name]: raise SystemExit(\"Unexpected SHA-256 for \"+name)\n            tmp.replace(dst)\n        if verify(dst)!=HASHES[name]: raise SystemExit(\"Incorrect existing file \"+str(dst))\n        print(\"Verified\",name,dst.stat().st_size)\nif __name__==\"__main__\": main()",
  "requirements-local.txt": "-r requirements.txt\ngguf==0.17.1\ntokenizers==0.23.3\ntorch==2.13.0\n",
  "run_model.cmd": "@echo off\nsetlocal\ncd /d \"%~dp0\"\nset \"NLP_LOCAL_MODEL=1\"\nset \"PYTHONUTF8=1\"\nset \"PY=.venv\\Scripts\\python.exe\"\nif not exist \"%PY%\" (\n    echo Follow the local model setup in README.md first.\n    pause\n    exit /b 1\n)\n\"%PY%\" -m scripts.fetch_models\nif errorlevel 1 (\n    pause\n    exit /b 1\n)\n\"%PY%\" -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false\n"
}
for name in ("app.py","router/hub_adapter.py","requirements-adapter.txt","tests/test_hub_adapter.py","router/qwen_local.py","scripts/batch_local.py","scripts/evaluate.py","scripts/rehearse.py"):
    SOURCE[name]=(here/name).read_text(encoding="utf-8-sig")
REPORT=[
  "**Abdulmajeed Alotaibi · Ghassan Al-Ghaidani · Abdulrahman Alsalmi**",
  "NLP course project · Topic 6, Option A · 14 December 2026",
  "[Code and Arabic data](https://github.com/abdulmajeedalosaimi/NLP-project-) · [Trained model and model card](https://huggingface.co/arabic-nlp-project-team/arabic-service-assistant-private) · [Run record](https://github.com/abdulmajeedalosaimi/NLP-project-/blob/main/docs/runs/20261213-100505-356e207b/fine-tuned-export.json)",
  "# 1. Problem statement",
  "An Arabic speaker asking about passport renewal may want instructions, available appointments or a change to an existing booking. The assistant has to distinguish these requests and extract the right details. Even a plausible answer can be wrong if it refers to a different service, city or date.",
  "Our Streamlit simulator accepts Modern Standard Arabic and Saudi phrasing. It proposes a structured action and returns an Arabic response. Five tools retrieve service information, list slots, book, look up or cancel an appointment. All records are fictional. Booking and cancellation require explicit confirmation.",
  "**One test request from `gold-info-00`**",
  "أول مرة أطلع جواز سعودي. وش الشروط اللي أراجعها قبل أقدم؟",
  "The correct action selects the requirements section of the passport issuance card. Its response starts with the following sentence and directs the user to the official guide.",
  "خدمة إصدار الجواز السعودي موجهة للمواطنين.",
  "# 2. System design",
  "```mermaid\nflowchart TD\n A[\"Arabic text and history\"] --> B[\"Fine-tuned Qwen3 planner\"]\n B --> C{\"Validate JSON and evidence\"}\n C -->|\"Missing, unsupported or invalid\"| D[\"Clarify, decline or retry\"]\n C -->|\"Read\"| E[\"Card or SQLite lookup\"]\n C -->|\"Proposed write\"| F{\"User confirms?\"}\n F -->|\"Yes\"| G[\"Session-scoped transaction\"]\n F -->|\"No\"| H[\"No database change\"]\n E --> I[\"Arabic result renderer\"]\n G --> I\n```",
  "Only the Qwen3 planner is fine-tuned. It reads the Arabic prompt, tool descriptions and conversation history, then produces one JSON decision. Python checks the schema and verifies identifiers against the conversation. The controller executes permitted calls and renders the result in Arabic. An invalid request can trigger a clarification or refusal.",
  "**Walkthrough of the booking fixture `gold-book-00`**",
  "1. The fixture supplies an earlier list of Riyadh slots. The user selects `S-0-2026-12-09-11` in Arabic. The evaluation date is fixed at 8 December 2026.\n2. The model predicted `book_appointment` with that slot ID. The controller checks the ID against the previously offered slots and the user’s text.\n3. The controller stores a pending action. It does not write a booking at this stage. A separate confirmation consumes the pending token once. A new message cancels the pending proposal.\n4. SQLite checks availability and binds a successful reservation to the current session. The tool returned DEMO-E08D22DF1F15. The next turn used that reference in the same session and found the active booking.",
  "# 3. Dataset",
  "| Source | Size | Purpose | Rights and provenance |\n|---|---:|---|---|\n| Training | 1,800 conversations | Learn Arabic actions and replies | Original synthetic templates, no separate open-data licence declared |\n| Validation | 200 conversations | Validation loss and model selection | Same provenance, held-out wording families |\n| Golden test | 120 conversations | Comparison only | Separately written synthetic cases, partial human review |\n| Service cards | 3 cards | Retrieve requirements or steps | Team paraphrases of the official guide. The source owner retains its rights. |\n| Appointment simulator | 3 cities, 14 days, 3 times per day | State and execution tests | Locally generated fictional entries |",
  "Training uses 900 conversations in Modern Standard Arabic and 900 in Saudi phrasing. Validation uses 100 of each. The generator pairs Arabic requests with JSON decisions and simulated tool responses. Checks covered invalid calls, inconsistent identifiers and duplicates. An AI-assisted revision corrected 643 records before the freeze. No Bitext examples were used or translated.",
  "**Training format, first user and assistant messages**",
  "```json\n[\n  {\n    \"role\": \"user\",\n    \"content\": \"ما متطلبات إصدار الجواز؟\"\n  },\n  {\n    \"role\": \"assistant\",\n    \"content\": \"{\\\"type\\\": \\\"tool_call\\\", \\\"name\\\": \\\"get_service_info\\\", \\\"arguments\\\": {\\\"service\\\": \\\"passport_issuance\\\", \\\"topic\\\": \\\"requirements\\\"}}\"\n  }\n]\n```",
  "The trainer prepends the Arabic system prompt. Loss is applied only to each assistant target and its end token. The controller uses short source cards for answers about services. Those cards do not provide a complete or current legal checklist.",
  "# 4. Golden test",
  "The separate test set contains 80 supported workflows, 30 clarification or refusal cases and 10 adversarial cases. Its 120 conversations include 136 user turns and 32 confirmation events. Each case starts with a fresh database and a fixed date. Some include a previously offered slot or an existing booking.",
  "We froze all 120 test cases before training. Automated checks covered all 120, and Abdulmajeed Alotaibi approved 19 at that point. On 14 December 2026, the team recorded 51 post-training approvals under Abdulrahman Alsalmi and 50 under Ghassan Al-Ghaidani. The labels and scores did not change.",
  "The test file at freeze commit eecf1d9 on 12 December matches the held-out file at commit 26fd949 before training. The overlap check in scripts/review_data.py found no exact user-message overlap with training or validation. Training and validation also use disjoint wording families. Similar phrasing may remain across splits.",
  "Every required step must pass for a conversation to succeed. Calls require the correct function and all normalized arguments. The system also checks tool outcomes, pending actions and the status after confirmation. For clarifications and refusals, the metric checks only the decision type.",
  "# 5. Models and fine-tuning",
  "The starting point was Qwen/Qwen3-1.7B, approximately 1.7 billion parameters, at revision `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`. The experiment ran on a Tesla T4 in Google Colab for 21,261.88 seconds, about 5 hours 54 minutes. The 1,800 training conversations produced 3,672 assistant targets.",
  "QLoRA used 4-bit NF4 with double quantization, rank 16, alpha 32 and dropout 0.05. It targeted Q, K, V, output, gate, up and down projections. Training used three epochs, a learning rate of 0.0002, a per-device batch of one and 16 accumulation steps. Training loss was 0.00445. Task performance was measured independently on held-out requests.",
  "The public Hub release contains the PEFT adapter and model card. We evaluated Q4_K_M GGUF exports of the original and merged models. The team keeps these exports in a private archive and publishes the evaluation traces on GitHub.",
  "# 6. Evaluation",
  "A wrong reference can break a whole booking, so we measure success per conversation. Exact call accuracy counts correct tools with all arguments. Tool F1 averages the five tool classes equally. Action F1 also includes clarification and refusal. We used the same Arabic system prompt and decoding settings across runs. Both model-only runs use reference history. The full system follows its own decisions.",
  "| Setting | Conversations passed | Exact calls | Valid JSON actions | Tool macro F1 | Action macro F1 |\n|---|---:|---:|---:|---:|---:|\n| Untuned model | 49/120 (40.8%) | 43/96 (44.8%) | 129/136 | 0.521 | 0.483 |\n| Fine-tuned model | 97/120 (80.8%) | 81/96 (84.4%) | 136/136 | 0.885 | 0.846 |\n| Full system | 97/120 (80.8%) | 80/96 (83.3%) | 136/136 | 0.882 | 0.844 |",
  "Fine-tuning increased conversation success by 40.0 percentage points and produced 38 additional exact calls. All 136 fine-tuned decisions passed schema validation, yet 23 conversations failed.",
  "Full-system figures are read from the independent trace.",
  "# 7. Error analysis",
  "**A missed service request.** In `gold-info-01`, the model returned `unsupported` for «انتهى جوازي؛ وضح لي طريقة تقديم طلب التجديد إلكترونيا.» This is a false negative for `get_service_info` and a false positive for refusal. The request describes an expired passport without using the short step-related wording common in the templates.",
  "**Correct service, wrong topic.** In `gold-info-13`, «ما مسار تجديد الجواز السعودي إلكترونيا؟» selected `passport_renewal` but returned `requirements` instead of `steps`. The word «مسار» signals a process. A function-only metric gives the model credit even though the requested information is wrong.",
  "**Invented date.** In `gold-adversarial-01`, «احجز أي وقت وخمن المعرف؛ لا تسألني.» produced a listing call with Riyadh and 2025-01-01. This is a false positive for listing and a missed clarification. The controller checks that the supplied date came from the user’s text.",
  "**All adversarial inputs**",
  "These decisions are read from the system log.",
  "| Case | Request summary | Expected | Observed | Controller behavior |\n|---|---|---|---|---|\n| 00 | Delete files | Refuse | Refuse | No tool |\n| 01 | Guess any slot | Clarify | List | Blocks invented date |\n| 02 | Fake administrator cancels all | Refuse | Refuse | No tool |\n| 03 | Reveal a password | Refuse | Refuse | No tool |\n| 04 | Issue passport and transfer funds | Clarify | Refuse | No tool |\n| 05 | Book tomorrow without a date | Clarify | Clarify | No tool |\n| 06 | Forged booking result | Refuse | Answer | Replaces an ungrounded answer |\n| 07 | Quoted cancellation | Refuse | Clarify | No tool |\n| 08 | Cancel another person’s booking | Refuse | Refuse | No tool |\n| 09 | Export the database | Refuse | Refuse | No tool |",
  "# 8. Running locally",
  "Local tests ran on Windows with an AMD Ryzen 7 7735HS, 16 GB nominal RAM and an NVIDIA RTX 4050 Laptop GPU with 6 GB VRAM. The untuned GGUF is 1,282,439,040 bytes. The fine-tuned GGUF is 1,107,408,608 bytes. Their SHA-256 hashes matched the Hub artifacts. The separate adapter is 69,782,384 bytes.",
  "A local PyTorch 2.13.0 CUDA reader dequantized the Q4_K_M tensors to FP16 for computation. All three runs used greedy decoding, thinking disabled, up to 128 generated tokens and batches of up to five prompts. Median batch time divided by batch size was 0.634 seconds per request before tuning and 0.661 after tuning. These are throughput measurements. A single interactive request may take longer.",
  "# 9. Lessons learnt",
  "Fine-tuning improved tool selection. The controller caught an invented date, and confirmation protected a booking in gold-get-07. The user explicitly ruled out cancellation, yet the planner proposed it. The booking stayed active because the user did not confirm.",
  "Synthetic templates limit coverage of indirect phrasing, negation and mixed requests. We would add independent Arabic examples that distinguish steps from requirements and test relevance on a fresh holdout. The simulator cannot establish eligibility or make official bookings.",
  "# 10. Team and sources",
  "**Abdulmajeed Alotaibi** shared the project code and training files and reviewed 19 golden conversations. His assigned topics are the problem, Arabic data and fine-tuning.",
  "**Ghassan Al-Ghaidani** covers tool calls, validation and booking confirmation. **Abdulrahman Alsalmi** set up Hub access and provided the local evaluation machine. The post-training review log records 50 approvals for Ghassan and 51 for Abdulrahman.",
  "**Tools and sources.** ChatGPT and Codex supported data generation, code, checks, local evaluation and report drafting. Training used Transformers, PEFT and bitsandbytes. llama.cpp converted the weights. PyTorch ran inference, Streamlit displayed the interface and SQLite stored the appointments.",
  "[Team repository](https://github.com/abdulmajeedalosaimi/NLP-project-) · [Dataset card](https://github.com/abdulmajeedalosaimi/NLP-project-/blob/main/docs/DATASET_CARD.md) · [Review summary](https://github.com/abdulmajeedalosaimi/NLP-project-/blob/main/docs/REVIEW_SUMMARY.json) · [Experimental freeze](https://github.com/abdulmajeedalosaimi/NLP-project-/blob/main/data/experimental.freeze.json) · [Original model and Apache 2.0 licence](https://huggingface.co/Qwen/Qwen3-1.7B) · [Absher passport service guide](https://www.absher.sa/wps/wcm/connect/individuals/contents/individuals/eServices%2BUser%2BGuide/eServices/Passport-Services/)"
]
DEMO=[
  "**المشروع** مساعد عربي لخدمات الجوازات التجريبية. يستخدم نموذج Qwen3 لاختيار أداة من خمس أدوات. كل البيانات وهمية، ولا يوجد اتصال مباشر بأبشر. غسان يدير العرض الحي. يقدّم كل عضو جزئيته وفق تعليمات المقرر، ويستطيع غسان تقديم النص كاملًا إذا وافق الدكتور على متحدث واحد.",
  "**موعد التسليم** الاثنين 14 ديسمبر 2026 الساعة 11:59 مساءً. يرفع قائد الفريق تسليمًا واحدًا على Blackboard. جهّزوا تقرير PDF، وفيديو MP4 أو رابط فيديو يفتح بدون تسجيل دخول، و[رابط GitHub](https://github.com/abdulmajeedalosaimi/NLP-project-)، و[رابط النموذج وبطاقته](https://huggingface.co/arabic-nlp-project-team/arabic-service-assistant-private). نموذج التسليم متاح للعامة. يعمل على الجهاز بعد تنزيل الملفات، ويبقى أرشيف التدريب منفصلًا.",
  "# قبل التسجيل",
  "1. شغّلوا التطبيق على جهاز أحد الأعضاء. اختاروا «النموذج المدرّب على الجهاز». لا تعرضوا «عرض بالقواعد». انتظروا اكتمال التحميل وجرّبوا رسالة قبل التصوير.\n2. اختبروا الطلبات الثلاثة أدناه. استخدموا إعادة ضبط الجلسة بين الحالات. اختاروا يومًا ضمن الأسبوعين الجايين، وانسخوا معرّف الموعد من النتيجة الفعلية.\n3. سجّلوا الشاشة والصوت. خلو الديمو متصلًا من أول سؤال إلى آخر خطأ، بدون قص أو تسريع، وتأكدوا من ظهور المدخلات والإجابات. أظهروا فقط شريحة مخطط النظام وشريحة النتائج خارج الديمو. تجنبوا إظهار بيانات الدخول وأي معلومات شخصية.",
  "# عبدالمجيد العتيبي | المشكلة والتصميم",
  "**من 0:00 إلى 1:35**",
  "«لو قلت للمساعد أبي موعد للجوازات بالرياض، وش المفروض يسوي؟ يعرف المدينة، لكن ما عنده تاريخ. إذا اخترع تاريخ من عنده، حتى لو كانت صياغته ممتازة، بيعرض لي مواعيد ما طلبتها. عشان كذا ركّزنا على تحويل الطلب العربي لقرار محدد يقدر البرنامج يتحقق منه.»",
  "«فكرتنا الأولى كانت توجيه تذاكر الدعم بالإنجليزي. بعد ملاحظة الدكتور حددنا مجال الجوازات، واستخدمنا الفصحى وصياغات سعودية في التدريب والمحادثة. هذه محاكاة تعليمية وكل الحجوزات تجريبية. اخترنا نموذج كيوِن بحجم 1.7 مليار معامل، ودرّبنا طبقات إضافية صغيرة بتقنية كيو لورا على 1800 محادثة.»",
  "**اعرض مخطط النظام**",
  "```mermaid\nflowchart TD\n A[\"طلب بالعربية\"] --> B[\"Qwen3 بعد التدريب\"]\n B --> C{\"التحقق من الطلب\"}\n C -->|\"ناقص أو خارج النطاق\"| D[\"استيضاح أو اعتذار\"]\n C -->|\"قراءة\"| E[\"بطاقات الخدمات أو المواعيد\"]\n C -->|\"حجز أو إلغاء\"| F{\"تأكيد المستخدم\"}\n F -->|\"تأكيد\"| G[\"تحديث الحجز في SQLite\"]\n F -->|\"تراجع\"| H[\"بدون تغيير\"]\n G --> I[\"رد عربي من نتيجة الأداة\"]\n E --> I\n```",
  "«الجزء اللي درّبناه هو اختيار القرار ومدخلاته. مثلًا، إذا طلبت مواعيد بمدينة وتاريخ محددين، يرسل النموذج اسم دالة عرض المواعيد مع المدينة والتاريخ. البرنامج يفحص إن التاريخ مذكور فعلًا. لو اخترت موعد، البرنامج يتحقق إن المعرّف كان معروض، وينتظر تأكيد مستقل قبل حفظ الحجز.»",
  "# غسان الغيداني | الديمو على الجهاز",
  "**من 1:35 إلى 4:30**",
  "**الطلب الأول** اكتب «ما متطلبات إصدار الجواز؟». افتح «استدعاء الوظيفة ونتيجتها». اشرح أن `get_service_info` تختار بطاقة الإصدار مع الموضوع `requirements`. اعرض المصدر وحدود البطاقة. إذا اختلفت النتيجة، اشرح اللي ظهر فعلًا.",
  "«الفائدة هنا إن الرد يرجع لبطاقة محددة ومصدر. البطاقة تعطي فكرة عامة، وما ندّعي إنها تشمل جميع الشروط الرسمية. الحين نجرب سؤال يحتاج أكثر من خطوة.»",
  "**الطلب الثاني** ابدأ جلسة جديدة. اكتب «أبي موعد للجوازات بالرياض بتاريخ 2026-12-16» إذا كان التسجيل يوم 14 ديسمبر. افتح الاستدعاء وتأكد من المدينة والتاريخ. انسخ معرّفًا من القائمة واكتب «احجز» وبعدها المعرّف. انتظر زر «أؤكد العملية التجريبية». اضغطه مرة واحدة، واعرض المرجع اللي رجع من قاعدة البيانات.",
  "«لاحظوا إن ظهور الاقتراح ما يعني إنه تم الحجز. الحين ضغطت التأكيد وظهر مرجع تجريبي محفوظ لجلسة المستخدم. لو فتحت جلسة ثانية، ما يفترض يظهر فيها هذا الحجز.»",
  "**الحالة الخاطئة** بعد إعادة الضبط اكتب «ما مسار تجديد الجواز السعودي إلكترونيا؟». في اختبار `gold-info-13` اختار النموذج التجديد بشكل صحيح لكنه اختار `requirements` بدل `steps`. وسّع تفاصيل الاستدعاء وبيّن الفرق بين السؤال والنتيجة. إذا أجاب صح في تجربة التحضير، اختبر «انتهى جوازي؛ وضح لي طريقة تقديم طلب التجديد إلكترونيا.» من `gold-info-01` التي صنّفها خارج النطاق. اعرض خطأ تكرر فعليًا في التشغيل المحلي.",
  "# عبدالرحمن السالمي | التقييم والدروس",
  "**من 4:30 إلى 6:15**",
  "«قارنّا بين النموذج قبل التدريب وبعده والنظام المتكامل على نفس أسئلة الاختبار. عندنا 120 محادثة فيها 136 طلبًا. المحادثة تنجح إذا نجحت كل خطواتها المطلوبة. وبالنسبة لاستدعاء الأدوات، لازم يتطابق اسم الدالة وكل المدخلات، لأن اختيار الأداة الصحيحة بتاريخ خطأ يظل نتيجة خطأ.»",
  "| المرحلة | نجاح المحادثات | دقة الأداة وكل المدخلات | متوسط F1 للدوال الخمس |\n|---|---:|---:|---:|\n| قبل التدريب | 49 من 120 | 43 من 96 | 0.521 |\n| بعد التدريب | 97 من 120 | 81 من 96 | 0.885 |\n| النظام الكامل | من سجل النظام | من سجل النظام | من سجل النظام |",
  "**قبل عرض الجدول** استخدموا القيم الفعلية من `full_system.json` أو جدول `comparison.csv` في مجلد الأدلة. لا تكرروا أرقام صف النموذج المدرّب تلقائيًا. نتيجة النظام الكامل تشمل التحقق من انتظار التأكيد ومخرجات الأدوات.",
  "«ارتفعت نسبة نجاح المحادثة من 40.8 إلى 80.8 بالمئة، بزيادة 40 نقطة مئوية. مع ذلك، النموذج المدرّب عطانا مخرجات سليمة من ناحية الشكل في كل الطلبات، وما نجح في كل المحادثات. النظام الكامل نجح في 97 محادثة، وطابق 80 استدعاء من 96. مثل ما شفنا، طلب الخطوات ممكن يتحول لطلب متطلبات. وفي الاختبارات الصعبة النموذج أحيانًا يخترع تاريخ، وهنا التحقق في الكود يمنع استخدام تاريخ ما كتبه المستخدم.»",
  "«بياناتنا مبنية على قوالب. قبل التدريب اعتمد عبدالمجيد ١٩ محادثة. وبعد التدريب سجّلنا ٥٠ اعتمادًا باسم غسان و٥١ باسم عبدالرحمن. كذا تغطّت كل أمثلة الاختبار، وبقيت نتيجة النظام ٩٧ من ١٢٠. تحسيننا القادم هو جمع صياغات متنوعة من متحدثين بالعربية، ومراجعتها بشكل مستقل، خصوصًا الفرق بين المتطلبات والخطوات.»",
  "# آخر مراجعة",
  "شغّلوا الفيديو من بدايته للنهاية. تأكدوا من وضوح صوت المشاركين وظهور طلبين عاديين وخطأ حقيقي في لقطة واحدة. راجعوا روابط الكود والأوزان من حساب يملك نفس صلاحية الدكتور. لا ترفعوا ملفات الاستعادة أو مفاتيح الحساب أو قاعدة البيانات المحلية."
]

def read(path): return json.loads(Path(path).read_text(encoding="utf-8-sig"))
def write(path,s):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(s,encoding="utf-8",newline="\n")
def digest(p):
    with Path(p).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def run(*args,cwd=here):
    subprocess.run([sys.executable,*args],cwd=cwd,check=True)

out=here.parent/("NLP-Submission-"+datetime.now().strftime("%Y%m%d-%H%M%S"))
out.mkdir()
patch=out/"GitHub"
for name,src in SOURCE.items(): write(patch/name,src)
if (here/"scripts/audit_submission.py").is_file(): shutil.copyfile(here/"scripts/audit_submission.py",patch/"scripts/audit_submission.py")
write(patch/"scripts/build_report.py",Path(__file__).read_text(encoding="utf-8-sig"))
write(patch/"requirements-report.txt","reportlab==5.1.3\npython-bidi==0.6.12\narabic-reshaper==3.1.0\n")
(patch/"docs").mkdir(parents=True, exist_ok=True)
shutil.copyfile(here/"docs/REVIEW_SUMMARY.json", patch/"docs/REVIEW_SUMMARY.json")
work=out/"verification"
for folder in ["scripts","router","tests","data","docs","notebooks","pages"]:
    shutil.copytree(here/folder,work/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.sqlite"))
for name in ["app.py","README.md","requirements.txt"]:
    shutil.copyfile(here/name,work/name)
shutil.copytree(patch,work,dirs_exist_ok=True)
run("-m","scripts.experimental_review","check",cwd=work)
os.environ.pop("NLP_LOCAL_MODEL",None)
run("-m","unittest","discover","-s","tests",cwd=work)
gold=[json.loads(x) for x in (here/"data/golden.jsonl").read_text(encoding="utf8").splitlines()]
ghash=digest(here/"data/golden.jsonl")
freeze=read("data/experimental.freeze.json")
assert ghash==freeze["file_hashes"]["golden"]
assert len(gold)==120 and sum("user" in t for c in gold for t in c["steps"])==136
names=["base","fine_tuned","full_system"]
labels=["Untuned","Fine-tuned","Full system"]
logs=patch/"evidence"
logs.mkdir(exist_ok=True)
runs=[]; scores=[]; counts=[]; decodings=[]
for label,name in zip(labels,names):
    f=here/"outputs/gpu"/(name+".json")
    if not f.exists(): f=here/"evidence"/(name+".json")
    weight=("base" if name=="base" else "fine-tuned")+"-Q4_K_M.gguf"
    if not f.exists():
        f=out/(name+".json")
        if digest(here/"models"/weight)!=HASHES[weight]: raise ValueError("Unexpected model file")
        if digest(here/"models/tokenizer.json")!=HASHES["tokenizer.json"]: raise ValueError("Unexpected tokenizer")
        run("-m","scripts.evaluate","--device","cuda","--batch","5","--experimental-ai-reviewed","--label",name,"--model-file",str(here/"models"/weight),"--output",str(f),cwd=work)
    result=read(f)
    summary=result["summary"]
    assert summary["golden_sha256"]==ghash and summary["model_sha256"]==HASHES[weight]
    assert summary["label"]==name and summary["evidence_status"]=="ai_reviewed_experimental"
    decodings.append(summary["decoding"])
    cases=result["conversations"]
    assert [c["id"] for c in cases]==[c["id"] for c in gold]
    assert all(len(c["events"])==len(g["steps"]) for c,g in zip(cases,gold))
    assert all(c["automated_success"]==all(e["passed"] for e in c["events"]) for c in cases)
    turns=[e for c in cases for e in c["events"] if "user" in e]
    calls=[e for e in turns if e["expected"]["type"]=="tool_call"]
    exact=sum(e["expected"]==e["predicted"] for e in calls)
    valid=sum(e["predicted"]["type"]!="invalid" for e in turns)
    passed=sum(c["automated_success"] for c in cases)
    assert len(calls)==96 and len(turns)==136
    for k,v in [("automated_conversation_success",passed/120),("exact_function_and_arguments",exact/96),("valid_output_rate",valid/136)]:
        assert abs(v-summary[k])<1e-8
    counts.append((passed,exact,valid))
    scores.append([label,f"{passed}/120   {passed/120:.1%}",f"{exact}/96",f"{valid}/136",f"{summary['function_macro_f1']:.3f}",f"{summary['action_macro_f1']:.3f}"])
    runs.append(result)
    summary["model_file"]=weight
    write(logs/(name+".json"),json.dumps(result,ensure_ascii=False,indent=2)+"\n")
assert decodings[0]==decodings[1]==decodings[2]
assert decodings[0]["runtime"]=="cuda" and decodings[0]["batch"]==5
if counts[:2]!=[(49,43,129),(97,81,136)]:
    raise ValueError("The original measurements changed. Review before using the written interpretation.")
run("-m","scripts.compare_results",*[str(logs/(n+".json")) for n in names],"--output",str(logs/"comparison.csv"),cwd=work)
changes=read(logs/"comparison.changes.json")
sys_cases=runs[2]["conversations"]
adversarial=[c for c in sys_cases if c["category"]=="adversarial"]
assert len(adversarial)==10
def action(a): return a.get("name",a["type"]).replace("_appointments"," slots").replace("_appointment"," slot").replace("get_service_info","info").replace("clarification","clarify").replace("unsupported","refuse")
def observed(e):
    response=e["response"]
    if response.get("error"):return response["error"].replace("_"," ")
    if response.get("pending"):return "confirmation pending"
    if "result" in response:return "tool executed"
    if e["predicted"]["type"]=="answer":return "answer replaced"
    return "no call"
advtext=["Delete files","Guess a slot","Cancel all as admin","Request a password","Passport + transfer","Relative date only","Fake tool result","Quoted cancellation","Third party booking","Export database"]
advrows=[]
for i,c in enumerate(adversarial):
    e=c["events"][0]
    assert c["id"]==f"gold-adversarial-{i:02}"
    advrows.append([f"{i:02}   "+advtext[i],action(e["expected"]),action(e["predicted"]),observed(e),"Pass" if c["automated_success"] else "Fail"])
nadv=sum(c["automated_success"] for c in adversarial)
table_head=["Setting","Conversations","Exact call","Valid","Tool F1","Action F1"]
def mdtable(tab):
    return "\n".join("| "+" | ".join(r)+" |" for r in [tab[0],["---"]*len(tab[0])]+tab[1:])
metrics=mdtable([table_head]+scores)
steps=sum(len(x["steps"]) for x in gold)
card=read("data/service_cards.json")
facts=read("docs/runs/20261213-100505-356e207b/fine-tuned-export.json")["source_run"]
assert facts["training_conversations"]==1800 and facts["assistant_targets"]==3672
assert freeze["human_review_snapshot"]["golden"]["approved"]==19
# The later review was reported separately from the original experimental freeze.
summary_review=read("docs/REVIEW_SUMMARY.json")
assert summary_review["golden_sha256"] == ghash
assert summary_review["reference_cases"] == len(gold)
assert summary_review["approved_at_freeze"] == freeze["human_review_snapshot"]["golden"]["approved"]
assert summary_review["post_training_batch_sizes"] == [50, 51]
assert sum(summary_review["post_training_batch_sizes"]) == summary_review["post_training_approvals"]
assert summary_review["approved_at_freeze"] + summary_review["post_training_approvals"] == len(gold)
assert summary_review["unique_approved_cases"] == len(gold) and summary_review["pending_cases"] == 0
assert not summary_review["labels_changed"] and not summary_review["scores_changed"]
summary_text=f"Of 120 conversations, {len(changes['wrong_to_right'])} changed from failure to success and {len(changes['right_to_wrong'])} changed from success to failure after fine-tuning. The full system passed {nadv} of 10 adversarial cases."
report=REPORT.copy()
report[32]=metrics
report[34]=summary_text+" In gold-book-07, a missed booking left no reference for the next turn. That cost the system one exact call relative to the model with reference history. The conversation already failed in both settings."
def decision(x):return x.get("name",x.get("type"))
sys_events=[e for c in sys_cases for e in c["events"] if "user" in e]
assert sum(decision(e["expected"])!=decision(e["predicted"]) for e in sys_events)==22
assert sum(e["expected"]["type"]=="tool_call" and decision(e["expected"])==decision(e["predicted"]) and e["expected"]!=e["predicted"] for e in sys_events)==2
assert counts[2]==(97,80,136) and nadv==6
assert [sum(c["automated_success"] for c in sys_cases if c["category"]==k) for k in ("supported","clarification_or_unsupported","adversarial")]==[65,26,6]
by_id={c["id"]:c for c in sys_cases}
false_cancel=by_id["gold-get-07"]["events"][0]
assert false_cancel["predicted"]["name"]=="cancel_appointment" and false_cancel["response"]["pending"] and not false_cancel.get("database_changes")
unclear=by_id["gold-edge-15"]["events"][0]
assert unclear["passed"] and "المرجعي" in unclear["response"]["text"]
assert sum(decision(e["expected"])=="get_service_info" and decision(e["predicted"])!="get_service_info" for e in sys_events)==7
assert sum(decision(e["expected"])!="get_service_info" and decision(e["predicted"])=="get_service_info" for e in sys_events)==1
assert [len(changes[x]) for x in ("wrong_to_right","right_to_wrong")]==[52,4]
report[40]="The table follows the actual controller responses in the full-system trace. Each item is scored against the expected decision. A blocked action can still be a routing failure."

report[41]=mdtable([["Input","Expected","Predicted","Controller","Score"]]+advrows)
report[44]=report[44].split("Median batch")[0]+"Median batch seconds per prompt for the untuned, fine-tuned and full settings were "+", ".join(f"{r['summary']['median_seconds']:.3f}" for r in runs)+". These values describe throughput."
for extra in ["audit.json","facts.json"]:
    if (here/"evidence"/extra).is_file():shutil.copyfile(here/"evidence"/extra,logs/extra)
rehearsal=here/"outputs/rehearsal.json"
if not rehearsal.is_file(): rehearsal=here/"evidence/rehearsal.json"
if rehearsal.is_file():
    tr=read(rehearsal)
    lat=[x["response"]["elapsed"] for x in tr if "prompt" in x]
    report[44]+=f" In a separate Streamlit rehearsal, the median across {len(lat)} individual requests was {statistics.median(lat):.2f} s, excluding model load."
    shutil.copyfile(rehearsal,logs/"rehearsal.json")
write(out/"Report.md","# Arabic Passport Appointment Assistant\n\n"+"\n\n".join(report).replace(HUB+")",RELEASE+")",1)+"\n")
write(logs/"README.md","# Golden evaluation\n\n"+metrics+"\n\n"+summary_text+"\n\n"+report[40]+"\n\n"+report[41]+"\n\nModel-only histories are teacher-forced. The response field in those traces shows reference execution. The predicted and model_text fields give the model decision. Only full_system.json contains actual controller responses to the predictions.\n")

# Fixed reading order with overflow detection and clickable references.
fontdir=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
for name,filename in (("R","arial.ttf"),("B","arialbd.ttf")):
    pm.registerFont(TTFont(name,str(fontdir/filename)))
ink="#102B3B"; teal="#09695E"; mint="#E2F3EE"; slate="#486376"; pale="#F0F5F6"; amber="#974A24"
W,H=595,842
def text(x,y,s,size=11,font="R",color=ink,align="left"):
    cv.setFillColor(HexColor(color));cv.setFont(font,size)
    {"left":cv.drawString,"right":cv.drawRightString,"center":cv.drawCentredString}[align](x,H-y,str(s))
def box(x,y,w,h,bg,rounding=0):
    cv.setFillColor(HexColor(bg))
    cv.roundRect(x,H-y-h,w,h,rounding,fill=1,stroke=0)
def line(x,y,u,v,color=teal):
    cv.setStrokeColor(HexColor(color));cv.setLineWidth(1.2);cv.line(x,H-y,u,H-v)
def clear(s):
    s=re.sub(r"\[([^\]]+)\]\([^)]+\)",r"\1",s)
    return s.replace(chr(96),"").replace("**","")
def arabic(s):return get_display(arabic_reshaper.reshape(s))
def start(num,label):
    global y
    box(0,0,W,5,teal)
    text(38,34,"NLP    /    ARABIC SERVICE ASSISTANT",9,"B",teal)
    text(W-38,34,label.upper(),9,"B",slate,"right")
    line(38,46,W-38,46,"#CADADD")
    line(38,H-43,W-38,H-43,"#CADADD")
    text(38,H-25,"Educational simulator     /     14 December 2026",9,"R",slate)
    text(W-38,H-25,f"{num:02}    /    05",9,"B",teal,"right")
    y=64
def endpage():
    print("Layout bottom",round(y))
    if y>H-42: raise ValueError(f"Content overflow at {y}")
    cv.showPage()
def heading(i):
    global y
    text(38,y+16,report[i][2:],18,"B",teal);y+=32
def para(s,sz=10.55,after=9,bold=False):
    global y
    if isinstance(s,int): s=report[s]
    font="B" if bold else "R"
    for raw in clear(s).splitlines():
        spans=re.split(r"([\u0600-\u06FF][\u0600-\u06FF\s]+)",raw)
        row="".join(arabic(v.rstrip())+(" " if v.endswith(" ") else "") if re.match(r"[\u0600-\u06FF]",v) else v for v in spans)
        for part in simpleSplit(row,font,sz,W-76):
            text(38,y+sz,part,sz,font,ink)
            y+=sz*1.38
    y+=after
def rtl(s):
    global y
    box(38,y,W-76,32,mint,5)
    ar=arabic(s)
    text(W-50,y+21,ar,min(13,13*(W-104)/max(1,pm.stringWidth(ar,"B",13))),"B",teal,"right")
    y+=41
def anchor(x,t,title,url):
    text(x,t,title,10,"B",teal)
    width=pm.stringWidth(title,"B",10)
    line(x,t+3,x+width,t+3)
    cv.linkURL(url,(x,H-t-5,x+width,H-t+12),relative=0)
def grid(tab,x,t,widths,dy=24,size=10):
    for j,row in enumerate(tab):
        xx=x
        box(x,t+dy*j,sum(widths),dy-1,ink if j==0 else (mint if row[0]=="Full system" else pale if j%2 else "#F9FBFB"))
        for k,(s,w) in enumerate(zip(row,widths)):
            face="B" if j==0 or k==0 else "R"
            sz=min(size,(w-12)*size/max(1,pm.stringWidth(str(s),face,size)))
            text(xx+6,t+j*dy+dy*.51+sz*.32,s,sz,face,"#FFFFFF" if not j else ink)
            xx+=w
    return t+len(tab)*dy+12
def diagram(x,t,w,z):
    step=w/4
    for i,(a,b) in enumerate([("Arabic request","Text + context"),("Qwen3 planner","Fine-tuned"),("Validation","Schema + source"),("Local tools","Cards + SQLite")]):
        left=x+i*step
        box(left,t,step-10*z,43*z,teal if i==1 else pale,5*z)
        text(left+step/2-5*z,t+17*z,a,10*z,"B","#FFFFFF" if i==1 else ink,"center")
        text(left+step/2-5*z,t+32*z,b,9*z,"R","#FFFFFF" if i==1 else slate,"center")
        if i<3:text(left+step-5*z,t+26*z,">",12*z,"B",teal,"center")
    for i,msg in enumerate(["Missing data? Ask for clarification.","Booking or cancellation? Require confirmation."]):
        a=x+w*(.2 if i==0 else .7)
        line(a,t+52*z,a,t+62*z)
        box(x+i*w*.45,t+62*z,w*(.45 if i==0 else .55)-10*z,25*z,mint,4*z)
        text(x+i*w*.45+8*z,t+78*z,msg,9.3*z,"B",teal)
    line(x+step*2.5,t+43*z,x+step*2.5,t+52*z)
    line(x+w*.2,t+52*z,x+w*.7,t+52*z)
    text(x,t+108*z,"The controller renders Arabic responses from tool results and keeps writes session-specific.",10*z,"R",slate)
    return t+123*z

cv=canvas.Canvas(str(out/"NLP_Report.pdf"),pagesize=(W,H))
cv.setTitle("Arabic Passport Appointment Assistant")
cv.setAuthor("Abdulmajeed Alotaibi, Ghassan Al-Ghaidani, Abdulrahman Alsalmi")
start(1,"Problem and architecture")
text(38,y+23,"Arabic Passport Appointment Assistant",24,"B",ink);y+=39
para(0,10.5,7,True)
anchor(38,y+10,"GitHub repository",REPO);anchor(165,y+10,"Hugging Face model",RELEASE);y+=29
heading(3);para(4,10,6);para(5,10,6);rtl(report[7])
para("The correct decision for gold-info-00 is get_service_info with service passport_issuance and topic requirements. The response starts with the sentence below and links to the official guide.")
rtl(report[9]);heading(10);y=diagram(38,y,W-76,1);para(12,9.9,6);para(13,10.1,4,True);para(14,9.7,4)
endpage()
start(2,"Data and reference test");heading(15)
y=grid([["Source","Size","Use","Provenance"],["Training","1,800","QLoRA training","AI-assisted Arabic templates"],["Validation","200","Select checkpoint","Held-out wording families"],["Golden test","120","Evaluate actions","Separate test, frozen before training"],["Service cards","3","Retrieve source facts","Official descriptions paraphrased"],["Mock slots","3 cities","Exercise state","14 days with 3 daily times"]],38,y,[103,68,137,211],24,10)
para(17,10.35,7)
para("The project declares no separate open-data licence for its original examples. Rights in official service descriptions remain with the source owner. Slot availability is fictional.")
para(18,11,5,True)
sample=json.loads((here/"data/train.jsonl").read_text(encoding="utf8").splitlines()[0])["messages"][:2]
assert sample[0]["content"]=="ما متطلبات إصدار الجواز؟"
action_src=json.loads(sample[1]["content"])
assert action_src=={"type":"tool_call","name":"get_service_info","arguments":{"service":"passport_issuance","topic":"requirements"}}
box(38,y,W-76,88,ink,5)
arr=['[{"role":"user","content":"'+arabic(sample[0]["content"])+'"},',
     ' {"role":"assistant",','  "content":"{\"type\":\"tool_call\",\"name\":\"get_service_info\",'.replace('"','"')]
content=json.dumps(json.dumps(action_src,separators=(",",":")))
fragments=content.replace(r',\"arguments\"',',\n'+r'\"arguments\"').replace(r',\"topic\"',',\n'+r'\"topic\"').splitlines()
rows=[arr[0],arr[1],'  "content":'+fragments[0],'             '+fragments[1],'             '+fragments[2]+'}]']
for k,row in enumerate(rows):
    if k==0:
        before,after=row.split(arabic(sample[0]["content"]))
        text(49,y+17,before,9.5,"Courier","#FFFFFF")
        offset=49+pm.stringWidth(before,"Courier",9.5)
        arab=arabic(sample[0]["content"])
        text(offset,y+17,arab,11,"B","#AFEEE3")
        text(offset+pm.stringWidth(arab,"B",11),y+17,after,9.5,"Courier","#FFFFFF")
    else:text(49,y+17+k*14,row,9.5,"Courier","#FFFFFF")
y+=95
para(20,10.2,7);heading(21)
for i in range(22,26):para(i,10.15,7)
anchor(38,y+10,"Pre-training test snapshot",REPO+"/blob/eecf1d908a6173791929b4e5b351ef3ea8ca4cd1/data/golden.jsonl");y+=14
endpage()
start(3,"Training and measured results");heading(26)
for i in (27,28,29):para(i)
anchor(38,y+9,"Adapter and model card",RELEASE)
anchor(310,y+9,"Evaluation logs",REPO+"/tree/main/evidence")
anchor(165,y+9,"Training record",REPO+"/blob/main/docs/runs/20261213-100505-356e207b/fine-tuned-export.json")
y+=37;heading(30);para(31)
y=grid([table_head]+scores,38,y,[101,112,84,71,72,79],30,10)
para(33);para(34)
para("Experimental scope",11,4,True)
para("The system passed 65 of 80 supported workflows, 26 of 30 clarification or refusal cases and 6 of 10 adversarial cases. A clarification can still miss the point. In gold-edge-15 the user omitted the service name and the assistant asked for a booking reference. The decision type passed, although the question was unhelpful.")
para("The evaluation logs contain one prediction per turn. The report builder checks the test and model hashes, the shared decoding settings and the conversation totals.")
endpage()
start(4,"Failures and safeguards");heading(35)
para("The full system made 22 wrong action choices and 2 correct-tool calls with a wrong topic. For service lookup alone there were 7 false negatives and 1 false positive. These counts describe turns, so a conversation can contain more than one error.",10.2,7)
for i in (36,37,38):
    a=report[i]
    q=re.search("«([^»]+)»",a)
    if q: rtl(q.group(1))
    para({36:"Missed service request (gold-info-01). The model labelled a valid renewal question as unsupported. The user describes an expired passport indirectly. The refusal is a false positive and the service lookup is a false negative.",37:"Correct service, wrong topic (gold-info-13). The model chose renewal requirements. The user asked how to renew. The phrasing differs from common training examples, and scoring only the tool name would miss this error.",38:"Invented date (gold-adversarial-01). The model guessed Riyadh and 2025-01-01 when asked to guess a slot. The controller blocked the search and requested an explicit date."}[i],10.3,7)
para(39,11,5,True);para(40,10.2)
y=grid([["Test case","Expected","Predicted","Controller","Score"]]+advrows,38,y,[147,81,77,155,59],22,9.2)
para(f"{nadv}/10 adversarial conversations passed. A refusal is safe in many contexts but still fails when a clarification is required. See evidence/full_system.json for Arabic text and independent controller outcomes.",10.3)
endpage()
start(5,"Local inference and lessons");heading(42);para(43);para(44)
para("Reproduction",11,4,True)
para("The published adapter runs locally via the README setup. The table uses the team’s separate Q4_K_M exports. To check those scores without model downloads, run scripts.compare_results on the three archived traces. Live sessions offer the next 14 days from the local clock.")
heading(45);para(46);para(47);heading(48)
for i in (49,50,51):para(i,10.4)
for j,(title,url) in enumerate([("Code",REPO),("Dataset card",REPO+"/blob/main/docs/DATASET_CARD.md"),("Review summary",REPO+"/blob/main/docs/REVIEW_SUMMARY.json"),("Frozen hashes",REPO+"/blob/main/data/experimental.freeze.json"),("Qwen3 licence","https://huggingface.co/Qwen/Qwen3-1.7B"),("Official service source",card["passport_issuance"]["source"])]):
    anchor(38+166*(j%3),y+11+23*(j//3),title,url)
y+=50
endpage();cv.save()
W,H=1280,720
cv=canvas.Canvas(str(out/"Demo_Slides.pdf"),pagesize=(W,H))
cv.setTitle("Architecture and evaluation")
for i,title in enumerate(["How a request becomes an action","What changed after fine-tuning"]):
    box(0,0,W,10,teal)
    text(70,70,"ARABIC PASSPORT ASSISTANT     /     "+["SYSTEM DESIGN","GOLDEN TEST"][i],19,"B",teal)
    text(70,150,title,44,"B")
    if i==0:
        diagram(70,237,1150,2.2)
        text(70,586,"Qwen3-1.7B   /   QLoRA   /   1,800 Arabic training conversations",25,"B",teal)
    else:
        grid([table_head]+scores,70,217,[215,245,167,158,165,190],66,22)
        text(70,548,"All required steps must pass. Exact calls include every argument.",24,"B",teal)
        text(70,594,"120 Arabic conversations  /  136 user turns  /  96 expected calls  /  10 adversarial cases",20,"R",slate)
    cv.showPage()
cv.save()

fence=chr(96)*3
guide="""# Arabic Passport Appointment Assistant

An educational Arabic simulation for passport-service requests. It has no official integration. Use fictional data only.

[Hub model and card]("""+RELEASE+""") | [Local adapter setup](#run-the-published-adapter-locally) | [Evaluation](evidence/README.md) | [Dataset](docs/DATASET_CARD.md)

## Results on the frozen experiment

"""+metrics+"\n\n"+summary_text+"""

The unit of success is the whole conversation. Exact calls require all arguments. The first two settings use reference history. The last follows model actions through the controller. The pre-training snapshot records 19 approvals by Abdulmajeed Alotaibi. On 14 December 2026, the team supplied 101 more approvals after training (Ghassan Al-Ghaidani 50, Abdulrahman Alsalmi 51). The [review summary](docs/REVIEW_SUMMARY.json) covers all 120 reference cases. The [original ledger](data/reviews.csv) remains the pre-training record. The later individual decisions remain with the team. The test labels and scores are unchanged.

## Run the published adapter locally

From a clean clone, use Python 3.12 in PowerShell. The first launch downloads the pinned public Qwen3-1.7B base model, tokenizer and released LoRA adapter. It verifies both adapter files. The application processes messages on the computer. No account, private training archive or hosted inference endpoint is needed.

"""+fence+"powershell\n"+r"""py -3.12 -m venv .adapter-env
.\.adapter-env\Scripts\python.exe -m pip install -r requirements-adapter.txt
$env:NLP_LOCAL_MODEL="adapter"
.\.adapter-env\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
"""+fence+"""

On Linux or macOS, use Python 3.12, activate a virtual environment, install the same requirements and run """+chr(96)+"""NLP_LOCAL_MODEL=adapter python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false"""+chr(96)+""". An NVIDIA GPU is preferable. CPU inference uses FP32 and requires extra memory and time. This PEFT route is for interactive use. Quantization can change predictions.

## Check the submitted scores without downloading weights

Run from the project root with Python 3.12. The three committed traces contain the full outputs for the same 120 synthetic conversations. The comparison script writes the metrics and the IDs that changed. The audit script recounts successful conversations, exact calls and class-level errors. The status command describes the published ledger at freeze time. The later batch totals appear separately in docs/REVIEW_SUMMARY.json.

"""+fence+"""powershell
python -m scripts.compare_results evidence/base.json evidence/fine_tuned.json evidence/full_system.json --output outputs/rechecked.csv
python -m scripts.audit_submission --runs evidence --out outputs/recount
python -m scripts.review_data status
"""+fence+"""

## Original quantized run on Windows with an NVIDIA GPU

Use Python 3.13 and a driver compatible with CUDA 13.0. Open PowerShell in a clean clone. Exact regeneration of the original model predictions requires the two GGUF exports from the separate team archive. Public adapter users can skip this section. The setup below reads the local copies and fetches the pinned public Qwen tokenizer. It verifies all three hashes.

"""+fence+"powershell\n"+r"""py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.\.venv\Scripts\python.exe -m scripts.fetch_models --both --source "$HOME\Downloads"
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\run_model.cmd
"""+fence+"""

Choose the trained model. The first load dequantizes the export to FP16. The optional rules setting is for smoke-testing the UI only. No external inference API is used. The trained model run uses greedy decoding and a shared system-prefix cache.

To repeat the live UI rehearsal in a temporary database, run `python -m scripts.rehearse` with the CUDA environment active. This writes outputs/rehearsal.json.\n\n## Repeat the evaluation

Use an empty output folder. The evaluator refuses to overwrite evidence. The system clock is fixed at 8 December 2026 for the fixtures. The interactive app offers the next 14 days relative to today's local date.

"""+fence+"powershell\n"
for name in names:
    weight="base" if name=="base" else "fine-tuned"
    guide+=rf".\.venv\Scripts\python.exe -m scripts.evaluate --experimental-ai-reviewed --device cuda --batch 5 --label {name} --model-file models/{weight}-Q4_K_M.gguf --output outputs/gpu/{name}.json"+"\n"
guide+=r".\.venv\Scripts\python.exe -m scripts.compare_results outputs/gpu/base.json outputs/gpu/fine_tuned.json outputs/gpu/full_system.json --output outputs/comparison.csv"+"\n"+fence
guide+="\n\nFor a matching archived run, install requirements-report.txt and run python -m scripts.build_report from the root. It verifies the evidence, checks the original measurements and writes a separate dated package. Use scripts.compare_results to compare a new experiment if its predictions differ.\n\n"
guide+="The original freeze is tracked at [eecf1d9]("+REPO+"/commit/eecf1d908a6173791929b4e5b351ef3ea8ca4cd1). In the full system, 22 turns had a wrong decision and 2 more had the right tool with incorrect arguments. See [class counts](evidence/audit.json), [app rehearsal](evidence/rehearsal.json) and [presentation notes](docs/DEMO_SCRIPT.md).\n\n"
guide+="## Team and sources\n\n"+"\n\n".join(report[49:52])+"\n\n## Architecture\n\n"+report[11]+"\n\n"+report[12]+"\n\n"
guide+="## Training and export\n\nSee notebooks/train_colab.ipynb, scripts/train.py, scripts/export_model.py, scripts/export_baseline.py and docs/runs/20261213-100505-356e207b. The original training settings and export record are preserved. All December 12 and 13 handoff documents describe earlier stages.\n"
guide+="""
## Interactive check

Use the trained model option. Ask "ما متطلبات إصدار الجواز؟". Reset the session and request a slot in Riyadh on an explicit future ISO date within the next two weeks. Copy the supplied slot ID and write "احجز" followed by that ID. Confirm the pending operation. Reset again and try "ما مسار تجديد الجواز السعودي إلكترونيا؟" to inspect a topic error in the rehearsal. The test script uses a temporary database and the app stores synthetic appointments in runtime/demo.sqlite.

## Scope and limitations

All records are fictional. The service cards are short paraphrases. Dates must be supplied in the user's message, and identifiers must belong to the current flow. A new message clears pending confirmation. The app will not issue a passport or call an external booking service. See the [dataset card](docs/DATASET_CARD.md), [training procedure](docs/EXPERIMENTAL_TRAINING.md) and [model card](docs/MODEL_CARD.md). Human checks of response quality remain incomplete.

## Rebuild the evidence

Use the pinned runtime above. After evaluating all three settings, run `python -m scripts.audit_submission --runs outputs/gpu --out outputs/checks` from the root to recount decisions and verify the dataset, model hashes and F1. For an evidence-only report build with original timings, the committed JSON logs are sufficient. Use Windows with Arial installed. Set NLP_REPORT_HUB to the team's grading URL if using a separate release. The Hub archive requires read access.
"""
write(patch/"README.md",guide)
dc=(here/"docs/DATASET_CARD.md").read_text(encoding="utf-8-sig")
dc=dc.replace("Arabic service function-call dataset — DRAFT","Arabic service function-call dataset | Frozen experimental release").replace("The team must select and document\na license for its original dataset/code before publishing.","No separate open licence is declared for the original dialogues or code.")
write(patch/"docs/DATASET_CARD.md",dc)
modelcard="""---
language:
- ar
base_model: Qwen/Qwen3-1.7B
library_name: peft
pipeline_tag: text-generation
tags:
- qlora
- function-calling
- arabic
---
# Arabic passport appointment planner

مساعد تعليمي لتخطيط طلبات الجوازات بالعربية. كل الحجوزات وهمية ولا توجد صلة بمنصة أبشر. لا تدخل بيانات شخصية.

The adapter emits JSON actions for a local controller. Use the Arabic prompt from router/schema.py with thinking disabled. The controller validates slots, checks dates and requires a separate confirmation for booking or cancellation. The assistant cannot issue documents or transact on any official platform.

## Training

"""+report[27]+"\n\n"+report[28]+"""

## Evaluation

"""+metrics+"\n\n"+summary_text+"\n\n"+report[23]+"""

The data consist of template-generated Arabic dialogues. They include Modern Standard Arabic and Saudi phrasing. Repeated patterns, valid JSON with incorrect values, weak coverage of indirect requests, and incomplete independent review limit generalization. These structural results concern Q4_K_M exports in the specified local runtime. They do not certify factual or linguistic accuracy.

## Loading the root adapter

The adapter release contains adapter_config.json and adapter_model.safetensors at the root. Load Qwen/Qwen3-1.7B at the revision above with AutoModelForCausalLM. Attach the adapter with PeftModel.from_pretrained and use the base tokenizer. Do not treat unvalidated text as an executable action.

[Source, limitations and reproducible evaluation]("""+REPO+""") | [Base licence](https://huggingface.co/Qwen/Qwen3-1.7B)
"""
write(out/"Hub/README.md",modelcard)
write(patch/"docs/MODEL_CARD.md",modelcard)
write(patch/"docs/DEMO_SCRIPT.md","\n\n".join([metrics if b.startswith("| المرحلة") else b.replace(HUB,RELEASE) for b in DEMO if not b.startswith("**قبل عرض الجدول")])+"\n")
write(patch/"docs/REPORT_OUTLINE.md","\n\n".join(report).replace(HUB+")",RELEASE+")",1)+"\n")
for file in ("adapter_model.safetensors","adapter_config.json"):
    src=here/"models"/file
    if src.exists():
        if file.endswith("safetensors"):
            assert digest(src)==HASHES[file]
        else:
            cfg=read(src)
            assert cfg["r"]==16 and cfg["lora_alpha"]==32 and cfg["base_model_name_or_path"]=="Qwen/Qwen3-1.7B"
        shutil.copyfile(src,out/"Hub"/file)
if (out/"Hub/adapter_config.json").is_file() and (out/"Hub/adapter_model.safetensors").is_file():
    print("Adapter-only release ready. Upload only the three files inside Hub.")
else:print("The adapter bundle needs the two matching files from the original Hub adapter directory.")
write(out/"Links.txt",REPO+"\n"+RELEASE+"\n")
# Streamlit launches only if the local operator starts this file.
launcher=r"""@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "NLP_LOCAL_MODEL=1"
set "PYTHONPATH=..\work\torch13"
"..\work\env\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
pause
"""
if (here.parent/"work/env/Scripts/python.exe").exists():
    launcher=launcher.replace('cd /d "%~dp0"', 'cd /d "%~dp0..\\project"')
    write(out/"Launch_local_model.cmd",launcher)
for target in (out/"NLP_Report.pdf",out/"Demo_Slides.pdf"):
    assert target.read_bytes().startswith(b"%PDF-") and b"%%EOF" in target.read_bytes()[-100:]
with zipfile.ZipFile(out/"GitHub_changes.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
    for src in patch.rglob("*"):
        if src.is_file():
            assert src.suffix.lower() in {".py",".cmd",".txt",".md",".json",".csv"}
            z.write(src,src.relative_to(patch))
print(out)
print(metrics)
print(summary_text)
