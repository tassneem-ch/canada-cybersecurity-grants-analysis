"""Three-layer cybersecurity classification: exact keyword, optional semantic, human review flag."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache

from core.config import load_json, settings
from core.utils import fast_fold, normalize_text

log = logging.getLogger("ccrf.classification")

CATEGORY_ORDER = [
    "network_security", "ai_cybersecurity", "ml_security", "cryptography", "post_quantum",
    "privacy_data_protection", "cloud_security", "distributed_systems_security",
    "software_app_security", "malware", "intrusion_detection", "digital_forensics",
    "cybercrime", "iot_security", "ics_security", "critical_infrastructure",
    "blockchain_security", "identity_access", "authentication", "human_centric",
    "awareness_social_engineering", "secure_communications", "governance_policy", "emerging",
]


@dataclass
class Taxonomy:
    terms: dict[str, tuple[str, float]] = field(default_factory=dict)  # normalized term -> (category, weight)
    labels: dict[str, dict[str, str]] = field(default_factory=dict)
    negatives: list[str] = field(default_factory=list)
    boosters: list[str] = field(default_factory=list)

    def add(self, category: str, phrases: list[str], weight: float) -> None:
        for phrase in phrases:
            norm = normalize_text(phrase)
            if not norm:
                continue
            if norm not in self.terms or self.terms[norm][1] < weight:
                self.terms[norm] = (category, weight)


@lru_cache(maxsize=1)
def load_taxonomy() -> Taxonomy:
    tax = Taxonomy()
    for fname, lang in (("keywords_en.json", "en"), ("keywords_fr.json", "fr")):
        data = load_json(fname)
        for key, cat in data["categories"].items():
            tax.labels.setdefault(key, {})[lang] = cat.get("label", key)
            for bucket, weight in (("strong", 3.0), ("medium", 2.0), ("weak", 1.0)):
                tax.add(key, cat.get(bucket, []), weight)
        tax.negatives.extend(normalize_text(t) for t in data.get("negative_context", {}).get("terms", []))
        tax.boosters.extend(normalize_text(t) for t in data.get("positive_context_boosters", []))
    return tax


@dataclass
class ClassificationResult:
    is_relevant: bool
    relevance_score: float
    main_category: str | None
    secondary_categories: list[str]
    matched_keywords: list[str]
    method: str
    verification_status: str
    category_scores: dict[str, float]

    def as_dict(self) -> dict:
        return {
            "is_relevant": self.is_relevant,
            "relevance_score": round(self.relevance_score, 2),
            "main_category": self.main_category,
            "secondary_categories": self.secondary_categories,
            "matched_keywords": self.matched_keywords,
            "method": self.method,
            "verification_status": self.verification_status,
            "category_scores": {k: round(v, 2) for k, v in self.category_scores.items()},
        }


class CyberClassifier:
    def __init__(self, semantic: bool | None = None):
        cfg = settings()["classification"]
        self.tax = load_taxonomy()
        self.min_score = float(cfg["min_relevance_score"])
        self.ambiguity_margin = float(cfg["ambiguity_margin"])
        self.require_strong = bool(cfg["require_strong_term"])
        self.semantic_enabled = cfg.get("semantic_enabled", False) if semantic is None else semantic
        self._semantic_model = None
        # fast prefilter: strong + medium terms, longest first
        phrases = [t for t, (_, w) in self.tax.terms.items() if w >= 2.0]
        phrases.sort(key=len, reverse=True)
        self._prefilter = re.compile("|".join(re.escape(p) for p in phrases)) if phrases else None
        # permissive prefilter (includes weak terms) for full-coverage candidate generation
        phrases_all = sorted(self.tax.terms, key=len, reverse=True)
        self._prefilter_any = re.compile("|".join(re.escape(p) for p in phrases_all)) if phrases_all else None
        self.max_terms = max((len(t.split()) for t in self.tax.terms), default=1)

    # ------------------------------------------------------------------
    def may_be_relevant(self, text: str) -> bool:
        if not text:
            return False
        return bool(self._prefilter and self._prefilter.search(fast_fold(text)))

    def may_match_any(self, text: str) -> bool:
        """True when any taxonomy term appears at all (strong, medium or weak).

        Used as a cheap prefilter before full classification on very large
        datasets, so that weak-term-only projects are still considered.
        """
        if not text:
            return False
        return bool(self._prefilter_any and self._prefilter_any.search(fast_fold(text)))

    def match_tiers(self, text: str) -> tuple[str, bool, bool]:
        """Fold once and report ``(folded, strong_medium_hit, any_hit)``.

        Bulk collectors call this on millions of rows; folding only once avoids
        the repeated ``fast_fold`` cost of ``may_be_relevant`` + ``may_match_any``.
        """
        folded = fast_fold(text)
        strong = bool(self._prefilter and self._prefilter.search(folded))
        permissive = True if strong else bool(
            self._prefilter_any and self._prefilter_any.search(folded)
        )
        return folded, strong, permissive

    # ------------------------------------------------------------------
    def _matches(self, text: str) -> list[tuple[str, str, float]]:
        tokens = text.split()
        found: dict[str, tuple[str, str, float]] = {}
        max_n = self.max_terms
        for i in range(len(tokens)):
            limit = min(max_n, len(tokens) - i)
            for n in range(1, limit + 1):
                phrase = " ".join(tokens[i:i + n])
                hit = self.tax.terms.get(phrase)
                if hit:
                    category, weight = hit
                    found[phrase] = (phrase, category, weight)
        return list(found.values())

    # ------------------------------------------------------------------
    def classify(self, title: str | None = None, abstract: str | None = None,
                 keywords: str | None = None, extra: str | None = None) -> ClassificationResult:
        # Title weighted twice: duplicates in evidence string
        parts = [title or "", title or "", abstract or "", keywords or "", extra or ""]
        text = normalize_text(" | ".join(p for p in parts if p))
        matches = self._matches(text)

        cat_scores: dict[str, float] = {}
        matched_terms: list[str] = []
        strong_found = False
        for term, category, weight in matches:
            cat_scores[category] = cat_scores.get(category, 0.0) + weight
            matched_terms.append(term)
            if weight >= 3.0:
                strong_found = True

        # de-duplicate keywords
        matched_terms = sorted(set(matched_terms))

        negative_hits = [t for t in self.tax.negatives if f" {t} " in text]
        positive_hits = [t for t in self.tax.boosters if f" {t} " in text]
        score = sum(cat_scores.values())
        if negative_hits and not strong_found:
            score -= 3.0 * len(negative_hits)
        if positive_hits and score > 0:
            score += min(1.5, 0.25 * len(positive_hits))
        # Cap single-category keyword stuffing effects
        score = min(score, 30.0)

        # Choose main/secondary: category with highest score; tie-break by taxonomy order
        ranked = sorted(
            cat_scores.items(),
            key=lambda kv: (-kv[1], CATEGORY_ORDER.index(kv[0]) if kv[0] in CATEGORY_ORDER else 99),
        )
        main = ranked[0][0] if ranked else None
        secondary = [c for c, _ in ranked[1:1 + int(settings()["classification"]["max_secondary_categories"])]]

        is_relevant = score >= self.min_score and (strong_found or not self.require_strong)
        ambiguous = False
        if is_relevant and len(ranked) > 1:
            if ranked[0][1] - ranked[1][1] <= self.ambiguity_margin:
                ambiguous = True
        if is_relevant and score < self.min_score + self.ambiguity_margin:
            ambiguous = True

        if not is_relevant:
            status = "not_relevant"
        elif ambiguous:
            status = "pending_review"
        else:
            status = "auto_accepted"

        method = "keyword_exact"
        if self.semantic_enabled:
            sem = self._semantic_score(title, abstract)
            if sem is not None:
                method = "keyword_exact+semantic"
                score += sem["boost"]
                if sem["main"] and (not main or sem["similarity"] > 0.55):
                    main = sem["main"]
                is_relevant = is_relevant or sem["similarity"] >= float(
                    settings()["classification"]["semantic_threshold"]
                )
                if is_relevant and status == "not_relevant":
                    status = "pending_review"

        return ClassificationResult(
            is_relevant=is_relevant,
            relevance_score=max(0.0, score),
            main_category=main,
            secondary_categories=secondary,
            matched_keywords=matched_terms[:40],
            method=method,
            verification_status=status,
            category_scores=cat_scores,
        )

    # ------------------------------------------------------------------
    def _semantic_score(self, title: str | None, abstract: str | None) -> dict | None:
        if not self.semantic_enabled:
            return None
        try:
            from sentence_transformers import SentenceTransformer, util  # type: ignore
        except Exception:
            return None
        if self._semantic_model is None:
            model_name = settings()["classification"].get("semantic_model")
            self._semantic_model = SentenceTransformer(model_name)
        anchors = _anchor_texts()
        text = f"{title or ''}. {abstract or ''}".strip()
        if not text:
            return None
        emb_text = self._semantic_model.encode(text, normalize_embeddings=True)
        emb_anchors = self._semantic_model.encode(list(anchors.values()), normalize_embeddings=True)
        sims = util.cos_sim(emb_text, emb_anchors)[0]
        best_idx = int(sims.argmax())
        best_sim = float(sims[best_idx])
        return {
            "main": list(anchors.keys())[best_idx],
            "similarity": best_sim,
            "boost": round(max(0.0, (best_sim - 0.3) * 4), 2),
        }


def _anchor_texts() -> dict[str, str]:
    return {
        "network_security": "network security, intrusion detection, firewalls, DDoS, secure routing and network monitoring",
        "ai_cybersecurity": "security of artificial intelligence and machine learning, adversarial attacks on models, trustworthy AI",
        "ml_security": "adversarial examples, model poisoning, membership inference and machine learning robustness",
        "cryptography": "cryptography, encryption, cryptographic protocols, cryptanalysis and secure computation",
        "post_quantum": "post-quantum cryptography, quantum-resistant algorithms and cryptographic migration",
        "privacy_data_protection": "privacy, personal data protection, anonymisation, differential privacy and surveillance",
        "cloud_security": "cloud computing security, containers, virtualisation and secure cloud infrastructure",
        "distributed_systems_security": "security of distributed systems, consensus, Byzantine faults and distributed ledgers",
        "software_app_security": "software and application security, vulnerabilities, exploits, fuzzing and program analysis",
        "malware": "malware, ransomware, spyware, botnets and malicious software analysis",
        "intrusion_detection": "intrusion detection, security monitoring, SIEM and threat hunting",
        "digital_forensics": "digital forensics, incident response, evidence recovery and forensic analysis",
        "cybercrime": "cybercrime, online fraud, phishing, identity theft and criminal exploitation of networks",
        "iot_security": "Internet of Things security, embedded and cyber-physical systems, firmware and device security",
        "ics_security": "industrial control systems, SCADA, operational technology and critical infrastructure security",
        "critical_infrastructure": "protection and resilience of critical infrastructure such as power grids and water systems",
        "blockchain_security": "blockchain and smart contract security, cryptocurrency and distributed ledger risks",
        "identity_access": "identity and access management, authorisation, privileges and federated identity",
        "authentication": "authentication, passwords, biometrics, multi-factor and passwordless login",
        "human_centric": "usable security, human factors, security behaviour and user-centred security",
        "awareness_social_engineering": "security awareness, phishing, social engineering and insider threats",
        "secure_communications": "secure and anonymous communications, end-to-end encryption and traffic analysis",
        "governance_policy": "cybersecurity governance, policy, law, regulation, standards and risk management",
        "emerging": "cybersecurity, cyber attacks, cyber threats, information security and digital resilience",
    }


@lru_cache(maxsize=1)
def get_classifier() -> CyberClassifier:
    return CyberClassifier()
