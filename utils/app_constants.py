import os
from dotenv import load_dotenv
load_dotenv()

MONGO_DB_URI = os.getenv("MONGODB_URI")
CF_AUDIENCE_ID = os.getenv("CF_AUD_ID")
CF_URL_CDN_CGI_CERTS = os.getenv('CF_URL_CDN_CGI_CERTS')
# Application (client) ID of app registration
CLIENT_ID = os.getenv("CLIENT_ID")
# Application's generated client secret: never check this into source control!
CLIENT_SECRET = os.getenv("CLIENT_SECRET")

# You can configure your authority via environment variable
# Defaults to a multi-tenant app in world-wide cloud
AUTHORITY = os.getenv("AUTHORITY", "https://login.microsoftonline.com/common")

# The absolute URL must match the redirect URI you set
# in the app's registration in the Azure portal.

# You can find more Microsoft Graph API endpoints from Graph Explorer
# https://developer.microsoft.com/en-us/graph/graph-explorer
ENDPOINT = "https://graph.microsoft.com/v1.0/users"  # This resource requires no admin consent

# You can find the proper permission names from this document
# https://docs.microsoft.com/en-us/graph/permissions-reference
SCOPE = ["User.ReadBasic.All"]

# Tells the Flask-session extension to store sessions in the filesystem
SESSION_TYPE = os.getenv("SESSION_TYPE", "filesystem")
# Using the file system will not work in most production systems,
# it's better to use a database-backed session store instead.
ENV = os.getenv("ENV")
DOWNLOAD_DIR = os.getenv("DIRECTORY")
JWT_SECRET = os.getenv("JWT_SECRET")
FLAG_DEBUG =  os.getenv("FLASK_DEBUG", "0")