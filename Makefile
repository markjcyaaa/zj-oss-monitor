# 浙江开源监控 · 本地调度（Windows 下用 make 或直接跑 python 命令）
PY = python

probe:
	$(PY) -m src.zjoss.probe

init:
	$(PY) -m src.zjoss.cli init

collect:
	$(PY) -m src.zjoss.cli collect --platform $(PLATFORM)

collect-test:
	$(PY) -m src.zjoss.cli collect --test

collect-supp:
	$(PY) -m src.zjoss.cli collect-supp

build:
	$(PY) -m src.zjoss.pipeline.build

export-static:
	$(PY) -m src.zjoss.export_static

review-export:
	$(PY) -m src.zjoss.pipeline.classify export-review

review-import:
	$(PY) -m src.zjoss.pipeline.classify import-review --file $(FILE)

qa:
	$(PY) -m src.zjoss.pipeline.qa

archive:
	$(PY) -m src.zjoss.pipeline.archive

restore:
	$(PY) -m src.zjoss.pipeline.archive restore

serve:
	$(PY) -m src.zjoss.cli serve

test:
	$(PY) -m pytest tests -v
