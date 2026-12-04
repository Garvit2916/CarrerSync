"""
Official company career-page links for discovered opportunities.

Links are curated to company-owned career domains. The dashboard resolves them
through the API at read time, so users always get a live HTTPS destination
instead of a stale/imported job-board URL.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional
from urllib.parse import quote_plus

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class _CompanyCareer:
    name: str
    url: str
    aliases: tuple[str, ...] = ()


def _normalize(value: str) -> str:
    """Lowercases and removes punctuation that varies between data sources."""
    return re.sub(r"[^a-z0-9]", "", (value or "").casefold())


# Keep this list aligned with the employer set used by the golden dataset and
# dashboard seed data. Aliases cover common legal/space variants.
_CAREERS: Dict[str, _CompanyCareer] = {
    "tcs": _CompanyCareer("TCS", "https://www.tcs.com/careers", ("tata consultancy services", "tata consultancy")),
    "infosys": _CompanyCareer("Infosys", "https://www.infosys.com/careers.html"),
    "wipro": _CompanyCareer("Wipro", "https://www.wipro.com/careers/"),
    "hcl": _CompanyCareer("HCLTech", "https://www.hcltech.com/careers", ("hcl technologies", "hcltech")),
    "techmahindra": _CompanyCareer("Tech Mahindra", "https://www.techmahindra.com/en-in/careers/", ("tech mahindra",)),
    "tata": _CompanyCareer("Tata", "https://www.tata.com/careers", ("tata group",)),
    "reliance": _CompanyCareer("Reliance", "https://www.ril.com/Careers.aspx", ("reliance industries",)),
    "google": _CompanyCareer("Google", "https://www.google.com/about/careers/applications/jobs/results/", ("alphabet",)),
    "microsoft": _CompanyCareer("Microsoft", "https://careers.microsoft.com/us/en/search-results"),
    "amazon": _CompanyCareer("Amazon", "https://www.amazon.jobs/en/search", ("amazon india",)),
    "apple": _CompanyCareer("Apple", "https://jobs.apple.com/en-us/search"),
    "meta": _CompanyCareer("Meta", "https://www.metacareers.com/jobs", ("facebook", "meta platforms")),
    "ibm": _CompanyCareer("IBM", "https://www.ibm.com/careers/search"),
    "oracle": _CompanyCareer("Oracle", "https://www.oracle.com/careers/search/"),
    "adobe": _CompanyCareer("Adobe", "https://careers.adobe.com/us/en/search-results"),
    "swiggy": _CompanyCareer("Swiggy", "https://www.swiggy.com/careers"),
    "zomato": _CompanyCareer("Zomato", "https://www.zomato.com/careers", ("eternal",)),
    "flipkart": _CompanyCareer("Flipkart", "https://www.flipkartcareers.com/", ("flipkart internet",)),
    "paytm": _CompanyCareer("Paytm", "https://paytm.com/careers", ("one97", "one97 communications")),
    "makemytrip": _CompanyCareer("MakeMyTrip", "https://www.makemytrip.com/careers/", ("make my trip",)),
    "curefit": _CompanyCareer("Curefit", "https://www.cure.fit/careers", ("cult.fit", "cure fit")),
    "byju": _CompanyCareer("BYJU'S", "https://byjus.com/careers/", ("byjus", "byju s", "think and learn")),
    "unacademy": _CompanyCareer("Unacademy", "https://unacademy.com/careers/"),
    "dream11": _CompanyCareer("Dream11", "https://www.dream11.com/careers", ("dream 11", "sporta")),
    "payu": _CompanyCareer("PayU", "https://www.payu.com/careers/", ("pay u",)),
    "razorpay": _CompanyCareer("Razorpay", "https://razorpay.com/careers/"),
    "stripe": _CompanyCareer("Stripe", "https://stripe.com/jobs"),
    "accenture": _CompanyCareer("Accenture", "https://www.accenture.com/in-en/careers"),
    "capgemini": _CompanyCareer("Capgemini", "https://www.capgemini.com/careers/"),
    "cognizant": _CompanyCareer("Cognizant", "https://careers.cognizant.com/global/en"),
    "deloitte": _CompanyCareer("Deloitte", "https://www2.deloitte.com/us/en/careers.html"),
    "ey": _CompanyCareer("EY", "https://www.ey.com/en_gl/careers"),
    "kpmg": _CompanyCareer("KPMG", "https://kpmg.com/xx/en/careers.html"),
    "pwc": _CompanyCareer("PwC", "https://www.pwc.com/gx/en/careers.html"),
    "goldmansachs": _CompanyCareer("Goldman Sachs", "https://www.goldmansachs.com/careers"),
    "jpmorgan": _CompanyCareer("JPMorgan Chase", "https://careers.jpmorgan.com/global/en/home"),
    "salesforce": _CompanyCareer("Salesforce", "https://careers.salesforce.com/"),
    "uber": _CompanyCareer("Uber", "https://www.uber.com/global/en/careers/list/"),
    "netflix": _CompanyCareer("Netflix", "https://jobs.netflix.com/"),
    "linkedin": _CompanyCareer("LinkedIn", "https://careers.linkedin.com/"),
    "nvidia": _CompanyCareer("NVIDIA", "https://www.nvidia.com/en-us/about-nvidia/careers/"),
    "samsung": _CompanyCareer("Samsung", "https://www.samsung.com/in/about-us/careers/"),
    "qualcomm": _CompanyCareer("Qualcomm", "https://careers.qualcomm.com/"),
    "intel": _CompanyCareer("Intel", "https://www.intel.com/content/www/us/en/jobs/locations/india.html"),
    "cisco": _CompanyCareer("Cisco", "https://jobs.cisco.com/"),
    "sap": _CompanyCareer("SAP", "https://jobs.sap.com/"),
    "vmware": _CompanyCareer("VMware", "https://careers.vmware.com/"),
    "x": _CompanyCareer("X", "https://careers.x.com/", ("twitter", "x corp")),
}

_ALIASES: Dict[str, str] = {}
for _key, _career in _CAREERS.items():
    _ALIASES[_key] = _key
    for _alias in _career.aliases:
        _ALIASES[_normalize(_alias)] = _key


class ApplyLink(BaseModel):
    """Resolved application destination for a company."""

    company: str
    url: str
    source: str = Field(description="'official-careers' or 'search-fallback'")
    is_direct: bool = Field(description="True when the URL is a company-owned career page")


def resolve_apply_link(company_name: str) -> ApplyLink:
    """Returns the official careers URL for a company, with a safe fallback."""
    key = _ALIASES.get(_normalize(company_name))
    career: Optional[_CompanyCareer] = _CAREERS.get(key) if key else None
    if career is not None:
        return ApplyLink(
            company=career.name,
            url=career.url,
            source="official-careers",
            is_direct=True,
        )

    query = quote_plus(f"{company_name.strip()} careers official")
    return ApplyLink(
        company=company_name.strip() or "Unknown company",
        url=f"https://www.google.com/search?q={query}",
        source="search-fallback",
        is_direct=False,
    )


def apply_links_for(company_names: list[str]) -> list[ApplyLink]:
    """Resolves a de-duplicated batch while preserving input order."""
    seen: set[str] = set()
    links: list[ApplyLink] = []
    for company_name in company_names:
        key = _normalize(company_name)
        if key in seen:
            continue
        seen.add(key)
        links.append(resolve_apply_link(company_name))
    return links
