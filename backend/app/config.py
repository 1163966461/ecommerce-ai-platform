"""全局配置：从环境变量 / .env 文件读取，未配置时使用默认值。"""
import os

try:
    from dotenv import load_dotenv

    # backend/.env
    _env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    load_dotenv(_env_path)
except ImportError:  # pragma: no cover
    pass


class Settings:
    """应用配置（简单起见用普通类，避免额外依赖）。"""

    # 数据库连接串。生产/开发使用 MySQL，例如：
    # mysql+pymysql://root:password@localhost:3306/ecommerce_ai?charset=utf8mb4
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost:3306/ecommerce_ai?charset=utf8mb4",
    )

    # 应用名称与端口
    APP_NAME: str = "电商 AI 智能商业平台 API"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # 前端地址（CORS 白名单，逗号分隔）
    CORS_ORIGINS: list = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip()
    ]

    # 启动时若数据表为空是否自动灌入种子数据
    AUTO_SEED: bool = os.getenv("AUTO_SEED", "true").lower() == "true"

    # 智谱 GLM 大模型（OpenAI 兼容接口）。不填 Key 则相关接口走内置模拟逻辑
    ZHIPU_API_KEY: str = os.getenv("ZHIPU_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "glm-4.7-flash")
    LLM_BASE_URL: str = os.getenv(
        "LLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/"
    )
    LLM_TIMEOUT: float = float(os.getenv("LLM_TIMEOUT", "20"))


settings = Settings()
