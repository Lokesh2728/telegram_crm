"""
Meta Ads API Explorer
---------------------
Fetches Meta Ads data in separate modules:
  1. Ad account information
  2. Campaign list
  3. Each campaign's insights
  4. Each campaign's ad sets
  5. Ad set insights
  6. Ads and ad insights

Usage:
    pip install requests

Set environment variables:
    META_ACCESS_TOKEN=your_token
    META_AD_ACCOUNT_ID=act_123456789
    META_API_VERSION=v22.0     (optional; adjust to a supported version)

Run:
    python meta_ads_explorer.py
    python meta_ads_explorer.py --module account
    python meta_ads_explorer.py --module campaigns
    python meta_ads_explorer.py --module campaign_insights
    python meta_ads_explorer.py --module adsets
    python meta_ads_explorer.py --module adset_insights
    python meta_ads_explorer.py --module ads
    python meta_ads_explorer.py --module ad_insights
    python meta_ads_explorer.py --module all

Results are saved in ./meta_ads_output as JSON files.
"""

import os
import json
import argparse
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
AD_ACCOUNT_ID = os.getenv("META_AD_ACCOUNT_ID", "").strip()
API_VERSION = os.getenv("META_API_VERSION", "v22.0").strip()
TARGET_CAMPAIGN_ID = "120255315117860581"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

OUTPUT_DIR = Path("meta_ads_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Add/remove fields as desired. If Meta rejects a field for the selected API version,
# the error response will identify the invalid/unsupported field.
ACCOUNT_FIELDS = [
    "id",
    "account_id",
    "name",
    "account_status",
    "currency",
    "timezone_name",
    "timezone_offset_hours_utc",
    "amount_spent",
    "balance",
    "spend_cap",
    "disable_reason",
    "is_prepay_account",
    "created_time",
]

CAMPAIGN_FIELDS = [
    "id", "name", "account_id", "objective", "buying_type",
    "status", "effective_status", "configured_status",
    "daily_budget", "lifetime_budget", "budget_remaining",
    "bid_strategy", "start_time", "stop_time", "created_time",
    "updated_time", "special_ad_categories", "special_ad_category",
    "issues_info",
]

ADSET_FIELDS = [
    "id", "name", "campaign_id", "account_id",
    "status", "effective_status", "configured_status",
    "daily_budget", "lifetime_budget", "budget_remaining",
    "bid_amount", "bid_strategy", "billing_event",
    "optimization_goal", "destination_type",
    "start_time", "end_time", "created_time", "updated_time",
    "targeting", "attribution_spec",
]

AD_FIELDS = [
    "id", "name", "account_id", "campaign_id", "adset_id",
    "status", "effective_status", "configured_status",
    "creative", "tracking_specs", "conversion_specs",
    "created_time", "updated_time",
]

# Broad, commonly used Insights fields. The Insights endpoint does not accept
# an unrestricted "all fields" wildcard; fields must be explicitly requested.
INSIGHT_FIELDS = [
    "account_id", "account_name",
    "campaign_id", "campaign_name",
    "adset_id", "adset_name",
    "ad_id", "ad_name",
    "date_start", "date_stop",
    "impressions", "reach", "frequency",
    "spend", "clicks", "unique_clicks",
    "inline_link_clicks", "unique_inline_link_clicks",
    "outbound_clicks", "unique_outbound_clicks",
    "ctr", "inline_link_click_ctr",
    "cpc", "cpm", "cpp",
    "cost_per_inline_link_click",
    "cost_per_unique_click",
    "cost_per_outbound_click",
    "actions", "action_values", "cost_per_action_type",
    "conversions", "conversion_values",
    "purchase_roas", "website_purchase_roas",
    "video_play_actions", "video_thruplay_watched_actions",
    "video_p25_watched_actions", "video_p50_watched_actions",
    "video_p75_watched_actions", "video_p95_watched_actions",
    "video_p100_watched_actions",
    "quality_ranking", "engagement_rate_ranking", "conversion_rate_ranking",
]

DATE_PRESET="yesterday"  # Options: today, yesterday, last_3d, last_7d, last_14d, last_28d, last_30d, last_90d, this_month, last_month, this_quarter, last_quarter, this_year, last_year


class MetaAdsExplorer:
    def __init__(
        self,
        access_token: str,
        ad_account_id: str,
        api_version: str,
        campaign_id: str | None = TARGET_CAMPAIGN_ID,
        date_preset: str = DATE_PRESET,
        start_date: str | None = None,
        end_date: str | None = None,
    ):
        if not access_token:
            raise ValueError("Missing META_ACCESS_TOKEN environment variable.")
        if not ad_account_id:
            raise ValueError("Missing META_AD_ACCOUNT_ID environment variable.")

        self.token = access_token
        self.account_id = ad_account_id
        self.campaign_id = campaign_id
        self.date_preset = date_preset
        self.start_date = start_date
        self.end_date = end_date
        self.base_url = f"https://graph.facebook.com/{api_version}"
        self.session = requests.Session()

    def _date_params(self) -> dict[str, str]:
        if self.start_date and self.end_date:
            return {"time_range": json.dumps({"since": self.start_date, "until": self.end_date})}
        return {"date_preset": self.date_preset}

    def request(self, endpoint: str, params: dict | None = None) -> dict:
        """GET a Graph API endpoint and raise a readable error on failure."""
        params = dict(params or {})
        params["access_token"] = self.token
        url = endpoint if endpoint.startswith("http") else f"{self.base_url}/{endpoint.lstrip('/')}"
        response = self.session.get(url, params=params, timeout=60)

        try:
            payload = response.json()
        except ValueError:
            response.raise_for_status()
            raise RuntimeError(f"Non-JSON response from Meta: {response.text[:500]}")

        if not response.ok or "error" in payload:
            error = payload.get("error", {})
            raise RuntimeError(
                f"Meta API error ({response.status_code}): "
                f"{error.get('message', response.text)} | "
                f"type={error.get('type')} code={error.get('code')} "
                f"subcode={error.get('error_subcode')}"
            )
        return payload

    def get_all_pages(self, endpoint: str, params: dict | None = None) -> list[dict]:
        """Fetch every page using Meta's paging.next URL."""
        params = dict(params or {})
        results = []
        payload = self.request(endpoint, params)

        while True:
            results.extend(payload.get("data", []))
            next_url = payload.get("paging", {}).get("next")
            if not next_url:
                break
            # paging.next includes its own token and cursor parameters.
            payload = self.request(next_url)

        return results

    @staticmethod
    def save_json(module_name: str, data: Any):
        path = OUTPUT_DIR / f"{module_name}.json"
        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
        print(f"\n[Saved] {path.resolve()}")

    @staticmethod
    def print_json(data: Any):
        print(json.dumps(data, indent=2, ensure_ascii=False))

    # ---------------------- 1. ACCOUNT INFO ----------------------

    def fetch_account_info(self):
        print("\n========== ACCOUNT INFORMATION ==========")
        data = self.request(self.account_id, {"fields": ",".join(ACCOUNT_FIELDS)})
        self.print_json(data)
        self.save_json("account_info", data)
        return data

    # ---------------------- 2. CAMPAIGNS ------------------------

    def fetch_campaigns(self):
        print("\n========== CAMPAIGNS ==========")
        if self.campaign_id:
            campaign = self.request(
                self.campaign_id,
                {"fields": ",".join(CAMPAIGN_FIELDS)},
            )
            campaigns = [campaign]
        else:
            campaigns = self.get_all_pages(
                f"{self.account_id}/campaigns",
                {"fields": ",".join(CAMPAIGN_FIELDS), "limit": 100},
            )
        self.print_json(campaigns)
        self.save_json("campaigns", campaigns)
        return campaigns

    # ---------------------- 3. CAMPAIGN INSIGHTS ----------------

    def fetch_campaign_insights(self, campaigns: list[dict] | None = None):
        if campaigns is None:
            campaigns = self.fetch_campaigns()

        output = {}
        print("\n========== CAMPAIGN INSIGHTS ==========")
        for campaign in campaigns:
            campaign_id = campaign.get("id")
            campaign_name = campaign.get("name", "")
            if not campaign_id:
                continue

            print(f"\n--- Campaign: {campaign_name} ({campaign_id}) ---")
            params = {
                "fields": ",".join(INSIGHT_FIELDS),
                "level": "campaign",
                "limit": 100,
                **self._date_params(),
            }
            try:
                insights = self.get_all_pages(f"{campaign_id}/insights", params)
                output[campaign_id] = {
                    "campaign_name": campaign_name,
                    "insights": insights,
                }
                self.print_json(insights)
            except Exception as exc:
                output[campaign_id] = {
                    "campaign_name": campaign_name,
                    "error": str(exc),
                }
                print(f"[Error] {exc}")

        self.save_json("campaign_insights", output)
        return output

    # ---------------------- 4. AD SETS ---------------------------

    def fetch_adsets(self, campaigns: list[dict] | None = None):
        if campaigns is None:
            campaigns = self.fetch_campaigns()

        output = {}
        print("\n========== AD SETS ==========")
        for campaign in campaigns:
            campaign_id = campaign.get("id")
            if not campaign_id:
                continue
            try:
                adsets = self.get_all_pages(
                    f"{campaign_id}/adsets",
                    {"fields": ",".join(ADSET_FIELDS), "limit": 100},
                )
                output[campaign_id] = {
                    "campaign_name": campaign.get("name"),
                    "adsets": adsets,
                }
                print(f"{campaign.get('name')}: {len(adsets)} ad set(s)")
            except Exception as exc:
                output[campaign_id] = {"error": str(exc)}
                print(f"[Error] {campaign.get('name')}: {exc}")

        self.save_json("adsets", output)
        return output

    # ---------------------- 5. AD SET INSIGHTS ------------------

    def fetch_adset_insights(self, campaigns: list[dict] | None = None):
        if campaigns is None:
            campaigns = self.fetch_campaigns()

        output = {}
        print("\n========== AD SET INSIGHTS ==========")
        for campaign in campaigns:
            campaign_id = campaign.get("id")
            if not campaign_id:
                continue
            try:
                adsets = self.get_all_pages(
                    f"{campaign_id}/adsets",
                    {"fields": "id,name", "limit": 100},
                )
            except Exception as exc:
                output[campaign_id] = {"error": f"Could not fetch ad sets: {exc}"}
                continue

            campaign_output = {}
            for adset in adsets:
                adset_id = adset.get("id")
                try:
                    insights = self.get_all_pages(
                        f"{adset_id}/insights",
                        {
                            "fields": ",".join(INSIGHT_FIELDS),
                            "level": "adset",
                            "limit": 100,
                            **self._date_params(),
                        },
                    )
                    campaign_output[adset_id] = {
                        "adset_name": adset.get("name"),
                        "insights": insights,
                    }
                    print(f"  {adset.get('name')}: {len(insights)} insight row(s)")
                except Exception as exc:
                    campaign_output[adset_id] = {
                        "adset_name": adset.get("name"),
                        "error": str(exc),
                    }
                    print(f"  [Error] {adset.get('name')}: {exc}")

            output[campaign_id] = {
                "campaign_name": campaign.get("name"),
                "adsets": campaign_output,
            }

        self.save_json("adset_insights_last_30d", output)
        return output

    # ---------------------- 6. ADS -------------------------------

    def fetch_ads(self, campaigns: list[dict] | None = None):
        if campaigns is None:
            campaigns = self.fetch_campaigns()

        output = {}
        print("\n========== ADS ==========")
        for campaign in campaigns:
            campaign_id = campaign.get("id")
            if not campaign_id:
                continue
            try:
                ads = self.get_all_pages(
                    f"{campaign_id}/ads",
                    {"fields": ",".join(AD_FIELDS), "limit": 100},
                )
                output[campaign_id] = {
                    "campaign_name": campaign.get("name"),
                    "ads": ads,
                }
                print(f"{campaign.get('name')}: {len(ads)} ad(s)")
            except Exception as exc:
                output[campaign_id] = {"error": str(exc)}
                print(f"[Error] {campaign.get('name')}: {exc}")

        self.save_json("ads", output)
        return output

    # ---------------------- 7. AD INSIGHTS -----------------------

    def fetch_ad_insights(self, campaigns: list[dict] | None = None):
        if campaigns is None:
            campaigns = self.fetch_campaigns()

        output = {}
        print("\n========== AD INSIGHTS ==========")
        for campaign in campaigns:
            campaign_id = campaign.get("id")
            if not campaign_id:
                continue
            try:
                ads = self.get_all_pages(
                    f"{campaign_id}/ads",
                {"fields": "id,name", "limit": 100},
                )
            except Exception as exc:
                output[campaign_id] = {"error": f"Could not fetch ads: {exc}"}
                continue

            campaign_output = {}
            for ad in ads:
                ad_id = ad.get("id")
                try:
                    insights = self.get_all_pages(
                        f"{ad_id}/insights",
                        {
                            "fields": ",".join(INSIGHT_FIELDS),
                            "level": "ad",
                            "limit": 100,
                            **self._date_params(),
                        },
                    )
                    campaign_output[ad_id] = {
                        "ad_name": ad.get("name"),
                        "insights": insights,
                    }
                    print(f"  {ad.get('name')}: {len(insights)} insight row(s)")
                except Exception as exc:
                    campaign_output[ad_id] = {
                        "ad_name": ad.get("name"),
                        "error": str(exc),
                    }
                    print(f"  [Error] {ad.get('name')}: {exc}")

            output[campaign_id] = {
                "campaign_name": campaign.get("name"),
                "ads": campaign_output,
            }

        self.save_json("ad_insights_last_30d", output)
        return output

    # ---------------------- RUN MODULES ---------------------------

    def run(self, module: str):
        if module == "account":
            self.fetch_account_info()
        elif module == "campaigns":
            self.fetch_campaigns()
        elif module == "campaign_insights":
            campaigns = self.fetch_campaigns()
            self.fetch_campaign_insights(campaigns)
        elif module == "adsets":
            campaigns = self.fetch_campaigns()
            self.fetch_adsets(campaigns)
        elif module == "adset_insights":
            campaigns = self.fetch_campaigns()
            self.fetch_adset_insights(campaigns)
        elif module == "ads":
            campaigns = self.fetch_campaigns()
            self.fetch_ads(campaigns)
        elif module == "ad_insights":
            campaigns = self.fetch_campaigns()
            self.fetch_ad_insights(campaigns)
        elif module == "all":
            account = self.fetch_account_info()
            campaigns = self.fetch_campaigns()
            self.fetch_campaign_insights(campaigns)
            self.fetch_adsets(campaigns)
            self.fetch_adset_insights(campaigns)
            self.fetch_ads(campaigns)
            self.fetch_ad_insights(campaigns)
        else:
            raise ValueError(f"Unknown module: {module}")


def main():
    parser = argparse.ArgumentParser(description="Explore Meta Ads API data by module.")
    parser.add_argument(
        "--module",
        default="all",
        choices=[
            "account", "campaigns", "campaign_insights",
            "adsets", "adset_insights", "ads", "ad_insights", "all",
        ],
        help="Choose which module to fetch (default: all).",
    )
    parser.add_argument(
        "--campaign-id",
        default=TARGET_CAMPAIGN_ID,
        help=f"Specific Meta Campaign ID to inspect (default: {TARGET_CAMPAIGN_ID}). Pass 'all' to fetch all campaigns.",
    )
    parser.add_argument(
        "--date-preset",
        default=DATE_PRESET,
        help=f"Meta date_preset when start/end not set (default: {DATE_PRESET}).",
    )
    parser.add_argument("--start-date", default=None, help="Optional YYYY-MM-DD start date")
    parser.add_argument("--end-date", default=None, help="Optional YYYY-MM-DD end date")
    args = parser.parse_args()

    campaign_id = None if (args.campaign_id or "").lower() == "all" else args.campaign_id

    try:
        explorer = MetaAdsExplorer(
            ACCESS_TOKEN,
            AD_ACCOUNT_ID,
            API_VERSION,
            campaign_id=campaign_id,
            date_preset=args.date_preset,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        explorer.run(args.module)
    except Exception as exc:
        print(f"\n[FATAL] {exc}")


if __name__ == "__main__":
    main()
