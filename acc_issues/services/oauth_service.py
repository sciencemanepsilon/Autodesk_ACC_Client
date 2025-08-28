"""Adapter for Autodesk ACC API calls."""
import requests
from time import time
from datetime import datetime
from threading import Lock
from forge_acc.settings import FORGE_CLIENT_RATE_LIMIT, FORGE_BASE_URL, FORGE_CLIENT_ID
from forge_acc.settings import FORGE_CLIENT_SECRET, FORGE_CALLBACK_URL
from urllib.parse import urlencode
import base64
import json
from typing import Optional, Dict, Any
from django.core.cache import cache #thread safe cache
from ..core.exceptions import AuthenticationError, TokenExpiredError


class ACC_Adaptor:
    AdaptorLock = Lock()
    LastReqTime = time()

    @classmethod
    def isRateLimitExceeded(cls):
        isExceeded = False
        with cls.AdaptorLock:
            diff = time() - cls.LastReqTime
            if diff < FORGE_CLIENT_RATE_LIMIT: isExceeded = True
            cls.LastReqTime = time()
        return isExceeded


class OAuthService:
    """Handles OAuth 3-legged authentication flow with Autodesk Forge/APS."""

    AUTHORIZE_URL = FORGE_BASE_URL +'/authentication/v2/authorize'
    TOKEN_URL = FORGE_BASE_URL +'/authentication/v2/token'
    REFRESH_URL = FORGE_BASE_URL +'/authentication/v2/token'
    SCOPES = ["data:read", "data:write", "data:create", "account:read", "account:write"]

    def __init__(self):
        self.client_id = FORGE_CLIENT_ID
        self.client_secret = FORGE_CLIENT_SECRET
        self.callback_url = FORGE_CALLBACK_URL
        self.ReqSession = requests.Session()
        self.ReqSession.headers.update({
            "Authorization": self._get_basic_auth_header(),
            "Content-Type":"application/x-www-form-urlencoded"
        })
        if not all([self.client_id, self.client_secret, self.callback_url]):
            raise ValueError("Missing required OAuth configuration")
    

    def get_authorization_url(self, state: str) -> str:
        """
        Generate the authorization URL for the OAuth flow.
        state: A unique state parameter for CSRF protection
        """
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.callback_url,
            "scope": " ".join(self.SCOPES),
            "state": state
        }
        auth_url = f"{self.AUTHORIZE_URL}?{urlencode(params)}"
        print(f"Generated authorization URL for state: {state}")
        return auth_url
    

    def exchange_code_for_token(self, code: str) -> Dict[str, Any]:
        """
        Exchange authorization code for access token.
        code: The authorization code from the callback
        Returns: Token response containing access_token, refresh_token, etc.
        Raises: AuthenticationError: If token exchange fails
        """
        data = {
            "grant_type":"authorization_code",
            "code":code, "redirect_uri":self.callback_url
        }
        try:
            response = self.ReqSession.post(self.TOKEN_URL, data=data, timeout=30)
            response.raise_for_status()
            token_data = response.json()
            self._cache_token(token_data)
            print("Successfully exchanged code for token")
            return token_data
        except requests.RequestException as e:
            print(f"Failed to exchange code for token: {e}")
            raise AuthenticationError(f"Token exchange failed: {e}")
    

    def _get_basic_auth_header(self) -> str:
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return f"Basic {encoded}"
    

    def _cache_token(self, token_data: Dict[str, Any]) -> None:
        expires_in = token_data.get("expires_in", 3600)
        token_data["expires_at"] = time.time() + expires_in - 60  #Subtract 60sec for safety
        
        # Cache for slightly less than actual expiration
        cache_timeout = max(expires_in -120, 60)
        cache.set("forge_token", token_data, cache_timeout)
        print(f"Cached token, expires in {expires_in} seconds")



    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        try:
            response = self.ReqSession.post(self.REFRESH_URL, data=data, timeout=30)
            response.raise_for_status()
            token_data = response.json()
        except requests.RequestException as e:
            print(f"Failed to refresh token: {e}")
            raise AuthenticationError(f"Token refresh failed: {str(e)}")

        self._cache_token(token_data)
        print("Successfully refreshed token")
        return token_data
    

    def get_valid_token(self) -> Optional[str]:
        """Returns: Valid access token or None if not found
        TokenExpiredError: If refresh token failed or cannot be refreshed
        """
        token_data = cache.get("forge_token")
        if not token_data:
            print("No token found in cache")
            return None
        
        expires_at = token_data.get("expires_at")
        if not expires_at: return None

        if expires_at < time():
            print("Token expired, attempting to refresh")
            refresh_token = token_data.get("refresh_token")
            if not refresh_token: raise TokenExpiredError("No refresh token available")

            try: new_token_data = self.refresh_token(refresh_token)
            except AuthenticationError as e: raise TokenExpiredError(f"Failed to refresh token: {str(e)}")
            return new_token_data["access_token"]

        return token_data.get("access_token")