from app.api.admin import admin_bp
from app.api.analytics import analytics_bp
from app.api.assets import assets_bp
from app.api.auth import auth_bp
from app.api.folders import folders_bp
from app.api.jobs import jobs_bp
from app.api.search import search_bp
from app.api.sharing import sharing_bp
from app.api.tags import tags_bp

ALL_BLUEPRINTS = [
    auth_bp, assets_bp, folders_bp, tags_bp, search_bp,
    sharing_bp, jobs_bp, analytics_bp, admin_bp,
]
