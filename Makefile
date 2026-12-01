.PHONY: install run test clean format lint neo4j-up neo4j-down neo4j-logs graph-init

# 虚拟环境路径
VENV := .venv
# Python 解释器
PYTHON := $(VENV)/bin/python
# 安装工具
PIP := $(VENV)/bin/pip
# Uvicorn 服务器
UVICORN := $(VENV)/bin/uvicorn
# 端口号
PORT := 8014
# PID 文件路径
PID_FILE := .uvicorn.pid

# 默认目标
all: install

# 安装依赖
install:
	$(PIP) install -r requirements.txt

# 运行开发服务器（后台运行）
run:
	$(UVICORN) app:app --host 0.0.0.0 --port $(PORT) --reload & echo $$! > $(PID_FILE)

# 查看运行状态
status:
	@if [ -f $(PID_FILE) ]; then \
		PID=$$(cat $(PID_FILE)); \
		if kill -0 $$PID 2>/dev/null; then \
			echo "Server is running on port $(PORT) (PID: $$PID)"; \
			netstat -tlnp | grep $$PID; \
		else \
			echo "PID file exists but server is not running. Cleaning up..."; \
			rm -f $(PID_FILE); \
		fi; \
	else \
		echo "Server is not running."; \
	fi

# 停止服务器
stop:
	@if [ -f $(PID_FILE) ]; then \
		PID=$$(cat $(PID_FILE)); \
		if kill -0 $$PID 2>/dev/null; then \
			echo "Stopping server (PID: $$PID)..."; \
			kill $$PID; \
			rm -f $(PID_FILE); \
			echo "Server stopped."; \
		else \
			echo "Server is not running. Cleaning up PID file..."; \
			rm -f $(PID_FILE); \
		fi; \
	else \
		echo "Server is not running."; \
	fi

# 运行测试（如果有测试文件）
test:
	$(PYTHON) -m pytest -v

# 清理临时文件
clean:
	rm -rf __pycache__
	rm -rf *.pyc
	rm -rf *.pyo
	rm -rf .pytest_cache
	rm -rf .coverage

# 格式化代码
format:
	$(VENV)/bin/black .

# 代码检查
lint:
	$(VENV)/binflake8 .

# ---------- Neo4j 图中间层 ----------
neo4j-up:
	docker compose up -d neo4j

neo4j-down:
	docker compose down

neo4j-logs:
	docker compose logs -f neo4j

graph-init:
	$(PYTHON) -m core.graph.schema
