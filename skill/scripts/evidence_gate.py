"""Local evidence guards for the frozen PBO study. No generated manuscript prose."""
import re
import json
from pathlib import Path
import science08
from closing_sections import plan_decision, is_improvements
import claim_checks

# Each protected assertion needs its own source, including in the overview and captions.
SOURCES = [
    (r"\b(?:17706609|17707405|5066653|CHEMBL3887280)\b",28),
    (r"\b(?:AID\s*2283374|48 AIDs|57 AIDs|31 genes.{0,12}14 terms)\b",28),
    (r"\b501\.2\s*nM\b",28),
    (r"\b(?:the (?:row|assay|record)|ChEMBL|potency)\b.{0,65}\b(?:inhibition versus substrate activity|inhibitor or substrate)\b|"
     r"\baltered prallethrin (?:internal )?exposure\b.{0,32}\bmetabolic hypothesis\b",28),
    (r"\b17 neural (?:readouts|assays)\b|\b2 (?:were )?active for both.{0,55}\b10 (?:were )?inactive for both.{0,55}\b5 (?:were )?discordant\b",29),
    (r"\b(?:CD69|NR4A2|45/46|428 gene.contrast)\b",32),
    (r"\b(?:R-HSA-211981|0\.0636|0\.0597)\b",31),
    (r"\b(?:0\.00330|3\.32\s*[×x]\s*10\s*[-−]?6|3\.32e-?0?6)\b",31),
    (r"\b(?:65|52) (?:shared |common )?nodes\b|\b(?:11/20|4/12|5/12)\b",26),
    (r"\b(?:KER\s*748|KE\s*(?:758|1983)|AO\s*402|AOP\s*442)\b",29),
    (r"\btacrolimus\b",42),
    # A database-question inventory may name ClinPGx without making a result
    # claim.  Require a saved result, control, or identifier before enforcing
    # the result source.
    (r"\bPA166157487\b|\bClinPGx\b(?=[^.]{0,100}\b(?:miss(?:ed|ing)?|no match|match(?:ed|es)?|positive|rs35599367|warfarin|permethrin)\b)",34),
    (r"\b3\s*(?:of|/)\s*111\b",23),
    (r"\b(?:2\.55|2\.62)\b.{0,40}(?:admission|seizure|1\.31|1\.06)", 20),
    (r"0\.00367\b|0\.341\b|(?:GSE53987|GSE251778).{0,65}(?:contrast|tested|gene|case)",32),
    (r"0\.059\b.{0,55}0\.213|0\.0273?\b",33),
    (r"south india|iyadurai|\b379\b.{0,45}(?:ingest|pyrethroid|patient)", 20),
    (r"bed[- ]?nets?|ilombe|3 (?:of|/) ?503", 16),
    (r"0\s*(?:of|/)\s*35\b|NCT03617926", 17),
    (r"34\s*(?:of|/)\s*94\b", 2),
    (r"31\s*(?:of|/)\s*407\b", 10),
    (r"\b8\s*(?:of|/)\s*111\b|0\.000198|0\.125\b|3\.48.fold", 23),
    (r"NR3C1.{0,80}(?:remov|omit|exclud|from|drop|fall|reduc)|(?:remov|omit|exclud).{0,25}NR3C1", 27),
    (r"\b0\.34[1]\b|0\.00367\b|0\.000306\b|20,?848\b|16,?333\b", 32),
    (r"\b1,?448\b|0\.0273?\b|0\.286\b|\bBRR\b|balanced repeated replication", 33),
    (r"\bSTRING\b.{0,80}(?:edge|channel|score|0\.700)", 30),
    (r"\bSTRING\b.{0,60}\b44\s*(?:of|/)\s*46\b|\b44\s*(?:of|/)\s*46\b.{0,60}\bSTRING\b",30),
    (r"\b(?:detected|sensitivity)\b.{0,90}\b0\.0593?\b|\b0\.0593?\b.{0,90}\b(?:detected|sensitivity)\b",33),
    (r"R-HSA-211945|hsa00980", 31),
]
RULES = [
    (r"\bTCPy\b\s*\)?\s+(?:is|was|are|were)\s+(?!not\b|never\b|neither\b)(?:"
     r"(?:(?:an?|the|a urinary)\s+)?(?:pyrethroid|pyrethrin)(?:s|[- ]class)?\s+"
     r"(?:metabolites?|biomarkers?|markers?)|"
     r"(?:(?:an?|the|a urinary)\s+)?(?:metabolites?|biomarkers?|markers?)\s+of\s+"
     r"(?:(?:an?|the|different|distinct)\s+){0,2}(?:pyrethroid|pyrethrin)(?:s| class(?:es)?)?\b)",
     claim_checks.Critical("3-PBA and TCPy represent different pesticide classes [14]. TCPy is an organophosphate-related marker.")),
    (r"(?:\b31\s*(?:of|/)\s*407\b\s+(?:were |were classified as )?severe(?:-only)?(?: cases?)?\b|"
     r"\b31\s+severe(?:-only)? cases?\b.{0,24}\b407\b)",
     claim_checks.Critical("Walters reports 31 of 407 cases in the combined moderate, high-severity, or fatal category [10].")),
    (r"(?:\b(?:primary choice|molecular ranking|lead(?:er)?|first[- ]place ranking|rank 1)\b"
     r"\s+(?:depends? on|requires?)\s+retaining (?:both (?:source types|EPA and PubChem|PubChem and EPA)|"
     r"(?:PubChem and EPA|EPA and PubChem) together)\b|"
     r"\bPBO\s*(?:\+|and|with|[-–/])\s*prallethrin\b.{0,55}\b(?:only when|requires?)\b"
     r".{0,25}\bboth (?:EPA and PubChem|PubChem and EPA)\b.{0,35}\b(?:lead|first|rank))",
     claim_checks.Critical("PBO + prallethrin stays first when either PubChem or EPA alone is removed. Only joint removal changes the leader [26].")),
    (r"\b(?:solid (?:navy |teal )?(?:lines?|links?|edges?) (?:denote|show|mark|indicate|represent)s? (?:the )?(?:inferred|hypothesized|proposed)|"
     r"dashe[ds] (?:orange )?(?:lines?|links?|edges?) (?:denote|show|mark|indicate|represent)s? (?:the )?(?:observed|measured|curated|database.recorded))\b",
     claim_checks.Critical("Solid navy records and solid teal computed overlaps differ from dashed orange hypotheses [26] [27] [28] [29].")),
    (r"\b(?:shared nodes?|common.nodes?|node (?:total|count|score)|(?:common|shared).node (?:score|count)) "
     r"(?:directly )?(?:prove|confirm|establish|quantif(?:y|ie)|measure|predict|demonstrate)(?:s|es)? (?:a |the )?(?:human |clinical |mixture )?(?:synergy|toxicity|risk|synergistic effects?)\b",
     claim_checks.Critical("The node total ranks overlap for follow-up [26]. Human joint effects remain unresolved.")),
    (r"\bpermethrin\s*(?:\+|and|with)\s*prallethrin\s+(?:leads?|led|ranks? first|ranked first)"
     r".{0,40}(?:after|when|without|excluding|removing).{0,25}\b(?:EPA|PubChem) (?:alone|only)\b",
     claim_checks.Critical("The change of leader requires removing both EPA and PubChem together [26].")),
    (r"\b(?:17 neural (?:readouts|assays)|19 (?:paired|shared) (?:assay IDs|AIDs))\b.{0,50}\b(?:in human cells|in humans|human neuronal cultures)\b",
     claim_checks.Critical("The matched KE 1983 assay readouts come from rat cells [29].")),
    (r"^(?!.*(?:prallethrin|permethrin|3\s*(?:/|of)\s*111))(?=.*\binventory\b).*\bq\s*=\s*(?!0\.125\b)0\.\d+",
     "Specify the pair for inventory BH values. The surveillance q is 0.125 [23]."),
    (r"\b(?:120 physical edges|26 functional edges|120 experimental edges)\b.{0,45}(?:STRING|prallethrin)|(?:STRING|prallethrin).{0,65}\b(?:120 physical edges|26 functional edges|120 experimental edges)\b",
     claim_checks.Critical("STRING for the molecular lead has 120 functional edges and 26 physical edges [30].")),
    (r"(?:PBO\s*(?:\+|and|with|–|-)\s*prallethrin|3\s*(?:of|/)\s*111).{0,30}(?:inventory|listings|products|co-occurrence).{0,30}\bq\s*=\s*0\.125\b",
     claim_checks.Critical("The PBO + prallethrin inventory q is 1.0. The q of 0.125 belongs to PBO + pyrethrins [23].")),
    (r"\bPBO\s*(?:\+|and|with|–|-)\s*prallethrin\b.{0,45}(?:\b8\s*(?:/|of)\s*111|\b7 shared genes\b)",
     claim_checks.Critical("PBO + prallethrin has 3/111 listings and 46 full-screen shared genes [23] [26].")),
    (r"\bPBO\s*(?:\+|and|with|–|-)\s*pyrethrins\b.{0,50}(?:65 nodes|46 shared genes|led the full network|3\s*(?:/|of)\s*111)",
     claim_checks.Critical("PBO + pyrethrins has 8/111 listings and 16 nodes [23] [26].")),
    (r"(?:full (?:screen|network)|all sources).{0,35}permethrin\s*(?:\+|and|with)\s*prallethrin\s+(?:first|1st|ranked first|leads|led)\b",
     "Full leader PBO + prallethrin. Permethrin + prallethrin leads after omitting EPA and PubChem [26]."),
    (r"(?:AID\s*2283374.{0,28}(?:mapped to|targeted|for|measured)\s*CYP3A4|(?:rs35599367|CYP3A4\*22).{0,35}(?:reduced|increased|predicted) (?:pesticide|prallethrin|PBO))",
     claim_checks.Critical("Check target context: AID 2283374 is SLC6A3 [28]. CYP3A4*22 here concerns tacrolimus [42].")),
    (r"(?:causes?|establishes|proves|confirms|demonstrates) (?:a )?human synerg(?:y|ism)",
     claim_checks.Critical("Human mixture synergy remains unresolved.")),

    (r"\b1,?640\b(?:(?!\b(?:1,?448|whereas|versus|compared with)\b)[^;]){0,55}\bboth\b(?:(?!\b1,?448\b)[^;]){0,40}\bdetected\b(?!\s*(?:(?:subset|model|group|sensitivity(?: analysis)?)\b|(?:N\s*=?\s*)?1,?448\b))",
     claim_checks.Critical("Both markers detected N=1,448. The full model N=1,640 includes nondetects [33].")),
    (r"\b(?:product model|primary (?:model|analysis|sample))\b(?:(?!\b(?:subset|sensitivity|versus|whereas|compared|detected model|1,?640)\b)[^;]){0,120}\b1,?448\b(?!\s+(?:with|who had|in the)\s+(?:both|detected)\b)",
     claim_checks.Critical("NHANES Product model N=1,640. Detected sensitivity subset N=1,448 [33].")),
    (r"\b(?:molecular[- ]overlap|expanded (?:shared[- ]gene|gene)|full (?:screen|network)) (?:leader|winner)\b(?!(?:.*\b(?:original four|reduced|excluding|without EPA)\b)).{0,70}\bpermethrin\s*(?:\+|and|with)\s*prallethrin\b",
     claim_checks.Critical("Full expanded screen: PBO + prallethrin leads with 46 genes and 65 nodes. Permethrin + prallethrin ranks second with 35 genes and 52 nodes [26].")),
    (r"\bpermethrin\s*(?:\+|and|with)\s*prallethrin\b.{0,35}(?:leads|ranks first|ranked first|rank 1)\b.{0,40}\b(?:full|expanded)\b",
     "Full screen leader PBO + prallethrin. Reduced screen leader permethrin + prallethrin [26]."),

    (r"\b(?:PBO|piperonyl butoxide)\b.{0,15}(?:via|through|to|→|-)\s*(?:AKT1|CASP4)\b|pyrethrins.{0,15}(?:via|through|to|→|-)\s*IL1B\b|\bIL1B\s+(?:for|from|via) pyrethrins",
     "Schizophrenia: PBO via IL1B, pyrethrins via AKT1 and CASP4 [27]."),
    (r"(?:\b(?:PBO|piperonyl butoxide)\b.{0,15}(?:via|through|→|-)\s*CYP2B6\b|pyrethrins.{0,15}(?:via|through|→|-)\s*CYP1A[12]\b).{0,40}(?:autism|ASD)",
     "Autism: PBO via CYP1A1/CYP1A2, pyrethrins via CYP2B6 [27]."),
    (r"\b(?:9|10|11|12|7)\s*(?:of|/)\s*111\b.{0,18}(?:products?|records?)|\b8\s*(?:of|/)\s*(?!111\b)1\d\d\b.{0,18}(?:products?|records?)",
     "Focal pair: 8 of 111 product records [23]."),
    (r"\b(?:8\s*(?:of|/)\s*111|PBO\s*(?:\+|and|with|–|-)\s*pyrethrins.{0,40}(?:inventory|co-occurrence|hypergeometric)).{0,100}\bq\s*[=<]\s*(?!0\.125\b)0\.\d+",
     "The focal inventory BH q is 0.125 [23]."),
    (r"(?:synergy|synergism) (?:in humans )?(?:is|was) (?:likely|demonstrated|evident|certain)|(?:predicts?|determines?) individual (?:risk|susceptibility)|(?:rules? out|excludes?) (?:a |an )?(?:human )?(?:interaction|synergism|synergy)",
     "Do not infer individual risk, clinical synergy or evidence of absence."),
    (r"(?:q\s*=\s*0\.341.{0,35}(?:within|among) (?:the )?(?:original )?12\b|q\s*=\s*0\.00367.{0,35}(?:across|among) (?:all )?20,?848)",
     claim_checks.Critical("Keep REV3L q=0.341 for 20,848 genes and q=0.00367 for the original 12 [32].")),
    (r"(?:surviv\w*|pass\w*|significan\w*).{0,90}(?:hypergeometric|0\.125\b)|0\.125\b.{0,65}(?:surviv|remain\w* significant)",
     "Inventory p=0.0001984, BH q=0.125 exceeds 0.05 across 630 pairs [23]."),
    (r"(?:bed[- ]?net|deltamethrin).{0,140}(?:without PBO in either|neither arm.{0,20}PBO|PBO (?:was |is )?(?:absent|excluded))|(?:neither|no) (?:study )?arm (?:included|contained) PBO",
     "Bed-net arms: deltamethrin alone vs deltamethrin plus PBO [16]."),
    (r"\bbinary (?:detect\w*|indicator|exposure)|(?:dichotomi\w*|binary).{0,30}(?:3-PBA|TCPy)",
     "Detected subset uses continuous centered log2 concentrations, n=1,448 [33]."),
    (r"temporal cortex|only REV3L (?:was|could be) (?:tested|measured|assayed)",
     "GSE53987: associative striatum, prefrontal cortex and hippocampus. All seven tested [32]."),
    (r"(?:12|twelve)\s*(?:to|→|->)\s*(?:9|nine).{0,60}NR3C1|NR3C1.{0,60}(?:12|twelve)\s*(?:to|→|->)\s*(?:9|nine)",
     claim_checks.Critical("NR3C1 omission: nine to three terms via a common gene [27].")),
    (r"(?:reaching significance|significant after correction|significantly expressed).{0,90}0\.341\b|0\.341\b.{0,50}(?:passed|met the threshold)",
     "REV3L q=0.341 across 20,848 genes, q=0.00367 within original 12 [32]."),
    (r"(?:proves?|proven|establish(?:es|ed)|confirm(?:s|ed)|demonstrate(?:s|d)) (?:a |the )?(?:human |clinical |causal )?(?:synerg(?:y|ism|istic effect)|psychiatric causation)|(?:synergy|synergism) (?:in humans )?(?:is|was) (?:confirmed|established|proven)|(?:causes?|induces?) (?:autism|schizophrenia|depression)",
     claim_checks.Critical("Human synergy remains untested [44]. Psychiatric causation is not assessed by the CTD and GEO evidence [27] [32].")),
]
FINAL = """FINAL_DECISION_REQUIRED_V1
Use Conclusion for the scientific decisions. Reserve the attempt, error, correction and verified consequence for the separate section Experimental Challenges and Improvements immediately following Conclusion. Give each decision in its own short declarative sentence. Explicitly name PBO + prallethrin as the full common-node leader for molecular follow-up [26]. Give the separate PBO + pyrethrins symptom surveillance priority [23] [2] or [23] [10]. Explain why human synergy remains unresolved. A single equivalent uncertainty statement about human joint effects anywhere in this section is sufficient. Do not append another summary. Do not combine the two pairs in a single sentence. Name permethrin + prallethrin as the leader after excluding both EPA and PubChem together [26].

Before returning JSON, perform a sentence-level citation preflight. Every quantitative result, database result and study observation must carry its own bracketed source before that sentence's final punctuation. Check captions separately. Keep interpretive evidence with its results. Explain once how omitting NR3C1 reduces common-gene mental terms from 9 to 3 [27]. The tissue and survey displays already carry the GSE53987 20,848-gene BH family [32] and NHANES Product N=1,640 versus Detected N=1,448 [33]. Give these denominators in prose only when needed for interpretation or absent from the displayed evidence. Preserve the decision and counterexample in Conclusion without repeating the data series."""
GUIDE = """AUTHORING_AND_CITATION_PREFLIGHT_V2
Prefer short paragraphs where the sentences build a single argument together. Preserve enough detail to explain why the counterexample matters.
Write concise declarative sentences in connected paragraphs. Give each paragraph a scientific question and develop it through related sentences in the same P block. A source change can require a new sentence without a new paragraph. Use the required figures priority_ranks, priority_network and priority_human and the required tables db_questions and analysis_corrections exactly once. Follow the ordered VISUAL PLAN for the other comparisons. Select by scientific contribution. The number of secondary figures or tables never triggers correction. Let figures carry the detailed values. Explain the decisive contrast immediately after each caption and avoid repeating rows or limitations.

Machine validation applies to prose and captions. Place bracketed citations before the final punctuation in the same sentence as each protected result. Never borrow a citation from the next sentence, a later sentence, an adjacent table, or another claim in the paragraph. Split sentences that combine different studies or sources. Use [20] for South India, [16] for bed nets, [17] for RID visits, [2] for 34/94, [10] for 31/407, [23] for inventory, [27] for NR3C1 omission, [28] for assay filtering, PBO potency and AID 2283374, [29] for AOP and neural readouts, [30] for STRING, [31] for every KEGG or Reactome result, [32] for every GEO result and denominator, [33] for every survey sample size and estimate, [34] for ClinPGx results and [42] for tacrolimus. Cite [24] for the database-question and correction-process displays, but add the scientific source in the same sentence when that process description repeats a protected scientific value.

Use exact rounded values below. When reporting inventory significance give p=0.0001984 and BH q=0.125 in the same sentence. Place both counts and [27] in the sentence describing how NR3C1 omission reduces common-gene mental terms from 9 to 3. Keep molecular selection [26] separate from surveillance [23] [2]. Summarize the two choices in the overview and reserve the final synthesis for Conclusion."""

CHECK_MESSAGES = ['Report p=0.0001984 and BH q=0.125 together [23].',
    'Give both counts for omission of NR3C1: 9 to 3 terms [27].',
    'Check hippocampal REV3L q and BH family [32].',
    'Check product term, 0.0273 in primary, 0.059 in detected subset [33].']

def mental_term_counts(sentence):
    # Source IDs such as [9] and [3] are not term counts.
    clean = re.sub(r"\[\d+\]", "", sentence)
    return bool(re.search(r"\b(?:9|nine)\b.{0,100}\b(?:3|three)\b", clean, re.I))


def issues(text, *, citation_locations=None):
    """Return actionable local feedback. Citation numbers alone do not validate a claim."""
    result = []
    sentences=science08.sentences(text.replace("−","-"))
    for i,s in enumerate(sentences):
        refs = {int(n) for n in re.findall(r"\[(\d+)\]", s)}
        reported_sources = set()
        clean = re.sub(r"\[\d+\]", "", s)
        clean = re.sub("piperonyl butoxide", "PBO", clean, flags=re.I)
        clean = re.sub(r"\b([pq])\s*(?:of|is|was|=)\s*(?=0?\.\d)",r"\1=",clean,flags=re.I)
        match = lambda p: re.search(p, clean, re.I)
        if match(r"\b(?:shared.gene count|Jaccard)\b.{0,100}\brank\w*") and not refs & {25,26}:
            result.append("Use molecular overlap sources [25] [26] for shared-gene ranks.")
        for pat, source in SOURCES:
            hit = match(pat)
            if not hit:
                continue
            if source==30 and re.fullmatch(
                    r"STRING (?:evidence )?channels?(?: and (?:pathway|background) (?:sensitivity|analysis|tests?))?",
                    clean.strip(),re.I):
                # A topic label alone contains no result or quantitative claim.
                continue
            if source in (16,20) and {16,20} <= refs:
                # Resolve the nearest following study ID, so correctly cited clauses coexist.
                anchor=re.search(pat,s,re.I)
                following=re.search(r"\[(16|20)\]",s[anchor.end():]) if anchor else None
                # One caption may end in a source cluster covering several studies.
                tail = re.search(r"(?:\[\d+\]\s*)+\.?$", s)
                cluster = set(re.findall(r"\[(\d+)\]", tail[0])) if tail else set()
                if (following and int(following[1])==source) or {"16","20"} <= cluster:
                    if not re.search(r"\[(?:16|20)\].+\b(?:bed[- ]net|south india)\b",s,re.I):
                        continue
                if following and int(following[1])==source:
                    continue
            elif source in refs:
                continue
            # A citation-led sentence may define the source for the immediately
            # following sentence in the same analysis.  Never borrow a citation
            # from a later sentence because that can make an unsupported result
            # appear grounded.
            scope={31:r"KEGG|Reactome|pathway|pair background|strict.subset|R-HSA|hsa00980",
                   33:r"NHANES|detected|product model|sensitivity model|TCPy|3-PBA",
                   27:r"NR3C1|common.gene (?:mental )?terms"}
            if (not refs and i and source in scope and match(scope[source])
                    and f"[{source}]" in sentences[i-1]
                    and re.search(scope[source],sentences[i-1],re.I)):
                continue
            if citation_locations is not None:
                location=dict(sentence=i+1,source=source,text=s)
                if location not in citation_locations:
                    citation_locations.append(location)
            if source not in reported_sources:
                result.append(f"Use [{source}] in this sentence for {hit[0][:55]}")
                reported_sources.add(source)
        for pat, reason in RULES:
            hit = match(pat)
            if hit and reason.startswith("Detected subset") and re.search(
                    r"(?:rather than|instead of|not)(?: using)?(?: a)?\s*$",clean[:hit.start()],re.I):
                continue
            if hit and not re.search(r"(?:does not|did not|cannot|fails to|no evidence .*?to)\s*$", clean[:hit.start()],re.I):
                result.append(reason)
        if match(r"hypergeometric|0\.000198|0\.125\b") and match(r"\bp\s*[=<]|0\.000198"):
            if not (match(r"\bp\s*=\s*0\.0001984\b") and match(r"\bq\s*=\s*0\.125\b")):
                result.append(CHECK_MESSAGES[0])
        if match(r"NR3C1") and match(r"remov|omit|exclu|delet|without") and match(r"terms?|disease") and not match(r"prallethrin|60 nodes"):
            if not mental_term_counts(s):
                result.append(CHECK_MESSAGES[1])
        if match(r"REV3L") and match(r"hippocamp|schizophren|20,?848"):
            for val in re.findall(r"\bq\s*=\s*([0-9.]+[0-9])",clean,re.I):
                if val not in {"0.341","0.00367","0.00214"}:
                    result.append(CHECK_MESSAGES[2])
        if (match(r"(?:3-PBA|TCPy|NHANES|marker).{0,80}(?:interaction|product term)|interaction (?:coefficient|estimate)")
                and not match(r"\b(?:modifier|heterogeneity|three[- ]way|female|male|education|per decade|age group)\b")):
            for val in re.findall(r"(?:interaction (?:coefficient|estimate)|product term|β|beta)\s*(?:of|=|was|is)?\s*([+-]?\d+\.\d+)",clean,re.I):
                if not (0.02699<=float(val)<=0.02731 or
                        (match(r"detect|subset|sensitivity|1,?448") and 0.05899<=float(val)<=0.05935)):
                    result.append(CHECK_MESSAGES[3])
    return list(dict.fromkeys(result))


def block_errors(text):
    """Collect detailed findings. Only Critical items can trigger automatic repair."""
    return list(dict.fromkeys([*issues(text), *science08.block_errors(text)]))


def advice(text):
    """Return non-blocking editorial advice for later inspection."""
    result=science08.advice(text)
    for sentence in science08.sentences(text):
        if not re.search(r"\[\d+\]",sentence) and any(re.search(p,sentence,re.I) for p,_ in SOURCES):
            result.append("Verify source proximity for: "+sentence[:90])
    return result

def validate_decision(blocks):
    text = ' '.join(b[1] for b in blocks if b[0]=='P')
    sentences = re.split(r"(?<=[.!?])\s+",text.lower())
    affirmative = [s for s in sentences if not re.search(
        r'\b(?:not|never|against|reject\w*|deprioriti\w*|no longer)\b',s)]
    def has(s, pattern):
        return bool(re.search(pattern, s))
    def pair(s, name):
        return (has(s,r'\bpbo\b|piperonyl butoxide') and has(s,r'\b'+name+r'\b')
                and not has(s,r'\bpermethrin\b'))
    if not any(pair(s,"prallethrin") and not has(s,r'\bpyrethrins\b') and '[26]' in s
               and has(s,r'node|molecular|network|screen|interaction|mechanis')
               and has(s,r'lead|\bled\b|first|top|priorit|rank(?:ed)?\s*1\b|select|strongest|highest|foremost|primary')
               for s in affirmative):
        raise ValueError("Final paragraph or closing section needs PBO + prallethrin as full common-node leader [26].")
    def has_surveillance_sources(s):
        if "[23]" not in s:
            return False
        if has(s,r"\[(?:2|10)\]"):
            return True
        return any(has(other,r"\[(?:2|10)\]") and has(other,r"surveillance|pyrethrins|cdc|34/94|31/407")
                   for other in sentences if "prallethrin" not in other)
    if not any(pair(s,"pyrethrins") and 'prallethrin' not in s and 'surveill' in s and
               has(s,r'priorit|select|focus|prefer|first|sentinel|choice|choos|chosen') and has_surveillance_sources(s) for s in affirmative):
        raise ValueError("Final paragraph or closing section needs PBO + pyrethrins as surveillance priority [23] [2] or [23] [10].")
    # Read the whole closing section. Equivalent statements need no extra paragraph.
    def concerns_joint_effect(s):
        return (has(s, r"\b(?:humans?|people|patients?|clinical|human populations?)\b") and
                has(s, r"synerg|(?:joint|combined|mixture|interactive|combined exposure) "
                       r"(?:health |toxic |human )?(?:effects?|responses?|risks?|toxicity|interaction)|"
                       r"(?:human|clinical|mixture) interaction"))
    def unresolved(s):
        if has(s, r"\b(?:no longer|not|never)\s+(?:un\w+|a hypothesis|an? open|unresolved)"):
            return False
        return has(s, r"\b(?:unresolved|unproven|uncertain|untested|undetermined|unconfirmed|unknown|unclear|"
                      r"open (?:research )?questions?|remains? a hypothesis|(?:require|need)s? further (?:testing|study|research|investigation)|"
                      r"yet to be (?:established|demonstrated|confirmed|tested)|"
                      r"(?:not (?:yet )?|never )(?:established|demonstrated|proven|confirmed|tested|measured)|"
                      r"cannot (?:be )?(?:establish|determine|confirm|infer|demonstrate)\w*)\b")
    joint = [s for s in sentences if concerns_joint_effect(s)]
    if (not any(unresolved(s) for s in joint) or
        any(not unresolved(s) and has(s, r"\b(?:is|are|was|were|has been|have been) (?:clearly )?"
                                         r"(?:established|confirmed|demonstrated|proven|resolved)\b") for s in joint)):
        raise ValueError("In the last paragraph or closing section explain that human synergy remains unresolved.")
    validate_texts([b[1] for b in blocks if b[0]=="P"])


def validate_texts(texts):
    errors = []
    for i,text in enumerate(texts,1):
        for reason in block_errors(text):
            errors.append(f"item {i}: {reason}")
    if errors:
        raise ValueError("Evidence mismatch: "+" | ".join(errors[:5]))

def review_manuscript(job, plan, sections):
    from editorial_audit import flags
    texts = [plan["title"],plan["short"],*plan["overview"]]
    for spec,items in zip(plan["sections"],sections,strict=True):
        texts.extend([spec["heading"],*(b[-1] for b in items)])
    validate_texts(texts)
    contextual=[]
    for spec,items in zip(plan["sections"],sections,strict=True):
        contextual.extend(science08.context_errors(spec["heading"],[b[-1] for b in items]))
    if contextual:
        raise ValueError("Evidence mismatch: "+" | ".join(dict.fromkeys(contextual)))
    for t in texts:
        if re.search(r"\bthree databases\b",t,re.I) and all(re.search(r"\b"+db+r"\b",t,re.I) for db in ("CTD","ChEMBL","EPA","PubChem")):
            raise ValueError("Check the source count: CTD, ChEMBL, EPA and PubChem are four sources.")
    idx = plan_decision(plan, sections)
    validate_decision(sections[idx] if idx is not None else [])
    missing=missing_anchors(plan,sections)
    if missing:
        raise ValueError("Missing required evidence: "+str(missing))
    hits = [(i,flags(t)) for i,t in enumerate(texts) if flags(t)]
    if hits:
        raise ValueError("Blocked text: "+str(hits))
    if job is None:return
    from week14 import selected_links
    selected_links(job,sections)
    recommendations = {str(i): advice(t) for i,t in enumerate(texts) if advice(t)}
    Path(job,"evidence-review.json").write_text(json.dumps(dict(
        checked_texts=len(texts),anchors=list(ANCHORS),decision="PBO + prallethrin / common nodes", surveillance="PBO + pyrethrins",
        human_synergy="unresolved",status="passed_rules",advice=recommendations),indent=2),encoding="utf8")



def corrections():
    return ({f"Use [{number}]" for _,number in SOURCES}
            | {"Use molecular overlap sources [25] [26] for shared-gene ranks."} | {reason for _,reason in RULES}
            | {reason for _,reason in science08.FACT_RULES} | set(CHECK_MESSAGES) | set(claim_checks.MESSAGES))


# One claim may be carried by a verified display where the display contains the value.
ANCHORS = {
    "reduced leader": (r"(?=.*\bpermethrin\b)(?=.*\bprallethrin\b)(?=.*(?:reduced|without|exclu|omit|remov|drop|withheld|withhold|leaving out|absen|stripp|restrict|minus))(?=.*(?:lead|led|top|first|highest|1/12|rank 1|overt|surpass|ahead|best|winner|1st))",26,{"priority_ranks","node_sensitivity"},"After omitting EPA and PubChem, permethrin + prallethrin leads with 6 nodes [26]"),
    "inventory": (r"\b8\s*(?:of|/)\s*111\b", 23, set(),
                  "8/111 products, p=0.0001984 and BH q=0.125 across 630 pairs [23]"),
    "inventory correction": (r"\bq\s*(?:=|of|is|was)\s*0\.125\b",23,set(),
                             "inventory p=0.0001984 and BH q=0.125 across 630 pairs [23]"),
    "shared genes": (r"\b(?:7|seven)\b.{0,45}(?:shared|common|genes?)|(?:shared|common) genes?.{0,35}\b(?:7|seven)\b",
                     26,{"identifier_trail","shared","audit5_comparison"},"seven shared genes after expansion [26]"),
    "mental terms": (r"NR3C1",27,set(),"NR3C1 omission reduces common-gene mental terms from 9 to 3 [27]"),
    "tissue": (r"0\.341\b",32,{"priority_geo"},"REV3L hippocampal contrast-wide q=0.341 [32]"),
    "survey": (r"0\.0273?\b",33,{"markers","h5_nhanes_validation","priority_survey"},"primary interaction beta=0.0273 [33]"),
    "modifiers": (r"0\.286\b",33,{"slope_modifiers","priority_human"},"minimum 3-PBA slope modifier BH q=0.286 [33]"),
}

def closing_correction(text):
    """Recognize a documented correction and its outcome in one closing P block."""
    clean = re.sub(r"\[\d+\]", "", text).casefold()
    # Match study-specific actions and results. These are cues for targeted
    # review, never a semantic proof or a reason to discard a draft.
    cases = (
        (26, r"\b(?:12|twelve)\b", r"fix|hold|held|same|common|restrict|constant|consisten|comparab|match|stable",
         r"eligib|evaluab|bias|confound|unequal|inconsisten|comparab|distort|"
         r"(?:chang|shift|vary|vari|differ|mix).{0,35}(?:cohort|candidate|composition|denominator|pair set|pool|pair count)|"
         r"(?:cohort|candidate pool|composition|denominator|pair set|pool|pair count).{0,35}(?:chang|shift|var|differ)",
         r"rank|leader|first|revers|lead\b|led\b|remained|source.depend|overtook|switch|isolat"),
        (28, r"\b57\b", r"\b48\b", r"aid|assay|target", r"human|ambigu|filter|single|conflict|dt40"),
        (30, r"VDR|CYP27B1|XRCC6P1", r"\b44\b", r"match|exact|identif|exclu|resolv|alias|remov"),
        (27, r"NR3C1", r"\b(?:9|nine)\b", r"\b(?:3|three)\b", r"omit|remov|exclu|without|drop",
         r"shared|common|mislead|inflated|sensitiv|depend"),
        (27, r"mirror|duplicat|conflict", r"dedup|exclu|remov|collaps|filter", r"\b30\b|\b7 genes\b|\bseven genes\b"),
        (32, r"BH|FDR|adjust|correct", r"lookup|denominator|famil|background|subset",
         r"contrast.wide|transcriptome|20,?848", r"0\.341|no discoveries|zero|no hits"),
        (33, r"survey|NHANES", r"weight|strat|replicat|BRR", r"naive|simple|design|cluster",
         r"0\.0273?|cross.{0,12}zero|includ.{0,12}zero"),
        (17, r"visit|repeat", r"210|pool|sum|independent", r"\b35\b"),
    )
    return any(f"[{source}]" in text and all(re.search(p,clean,re.I) for p in patterns)
               for source,*patterns in cases)


def node_rule(texts):
    """Require the same-gene route and use of the score in cited prose, not just a ranking graphic."""
    cited=" ".join(t for t in texts if "[26]" in t)
    return all(re.search(pattern,cited,re.I) for pattern in (
        r"(?:shared|common|overlap|intersect).{0,40}(?:gene|entrez)|genes?.{0,40}(?:shared|common|overlap)",
        r"MeSH|psychiatric (?:IDs?|terms?|disorders?)|mental.health (?:IDs?|terms?)",
        r"(?:via|through|by way of|linked to|mapped to|from|connected to|associated with|reached by).{0,32}(?:genes?|entrez)|"
        r"same.gene|shared.gene (?:path|link)|(?:genes?|entrez).{0,40}(?:reach|lead to|connect|linked to|map to).{0,40}(?:term|MeSH|ID)",
        r"rank|prioriti|follow.up|higher|highest|order|lead|select|first",
        r"sum|plus|add|combin|total|\+|\b65\b|count",
    ))


def missing_anchors(plan,sections):
    texts = list(plan["overview"])
    displays = set()
    for items in sections:
        for block in items:
            texts.append(block[-1])
            if block[0] in ("TABLE","FIG"):
                displays.add(block[1])
    sentences = [s for t in texts for s in re.split(r"(?<=[.!?])\s+",t)]
    missing = {}
    idx = plan_decision(plan, sections)
    decision = sections[idx] if idx is not None else []
    reflection = next((items for spec, items in zip(plan.get("sections", []), sections)
                       if is_improvements(spec.get("heading", ""))), decision)
    if "priority_ranks" in displays:
        prose = [*plan["overview"], *(b[1] for items in sections for b in items if b[0]=="P")]
        if not node_rule(prose):
            missing["node rule"] = ("Next to the ranking interpretation, explain the follow-up rule [26]. "
                "Sum distinct shared Entrez genes and distinct psychiatric MeSH IDs reached through those genes. "
                "Rank larger totals first, allow ties and distinguish missing data from zero. The score measures overlap.")
        if not any(closing_correction(b[1]) for b in reflection if b[0]=="P"):
            missing["closing correction"] = ("Supply a single paragraph under Experimental Challenges and Improvements after Conclusion. "
                "Give the attempted comparison, error, correction and verified consequence. Explain changing eligibility, "
                "holding the same 12 pairs fixed and what this resolves about the ranking [26]. Cite each result. "
                "Keep the existing decisions and avoid repeating the counterexample.")
    for name,(pattern,source,alternatives,description) in ANCHORS.items():
        if name=="reduced leader" and "priority_ranks" in displays:
            # The plot shows ranks, but the scientific decision needs an explicit counterexample.
            closing=[s for block in decision if block[0]=="P" for s in science08.sentences(block[1])]
            if not any("[26]" in s and re.search(pattern,s,re.I) and
                       (("epa" in s.lower() and "pubchem" in s.lower()) or
                        re.search(r"\b(?:both|two|dual|joint|simultaneous|double)\b", s, re.I)) and
                       not re.search(r"\b(?:never|not|no longer)\s+(?:the |a )?(?:lead|led|rank|top|first|highest)",s,re.I)
                       for s in closing):
                missing[name]="In Conclusion: "+description
            continue
        if alternatives & displays:
            continue
        if not any(f"[{source}]" in s and re.search(pattern,s,re.I)
                   and (name!="mental terms" or mental_term_counts(s))
                   for s in sentences):
            missing[name]=description
    if not ({"node_sensitivity","priority_ranks"} & displays):
        missing["node_sensitivity"]="FIG priority_ranks or TABLE node_sensitivity"
    required = ["db_questions","analysis_corrections","priority_network"]
    # Current complete-report runs use priority_ranks and priority_human
    # together.  Retain support for frozen legacy sectioned runs whose
    # registered ranking table is node_sensitivity.
    if "priority_ranks" in displays:
        required.append("priority_human")
    for key in required:
        if key not in displays:
            missing[key]=("FIG " if key.startswith("priority_") else "TABLE ")+key+" with interpretation"
    return missing


def verify_render(job, lines):
    """Compare saved content in order with verified Solar events before publication."""
    from docx import Document
    from docx.oxml.ns import qn
    from compose import ROOT, sha, charts
    from manuscript import display_caption, display_key, display_source_path
    from display_layout import caption_view
    import hashlib
    from reference_numbering import renumber_events
    lines, _ = renumber_events(lines, strict=True)
    pending = job/'pending.docx'
    doc = Document(pending)
    import generation_record
    if any(line[0]=="RECORD" for line in lines):
        generation_record.validate_document(doc)
    for paragraph in doc.paragraphs:
        if paragraph.style.name != "Caption":
            continue
        key=display_key(paragraph.text)
        path=display_source_path(key) if key else None
        if path and (not paragraph.text.endswith(f"(Source: {path})") or
                     not (ROOT/path).is_file()):
            raise ValueError("Rendered caption does not end with its registered experiment/ source file")
    actual = []
    for element in doc._element.body:
        if element.tag == qn('w:tbl'):
            for row in element.findall(qn('w:tr')):
                actual.append(('ROW', *(''.join(cell.itertext(qn('w:t'))) for cell in row.findall(qn('w:tc')))))
        elif element.tag == qn('w:p'):
            pictures = list(element.iter(qn('a:blip')))
            for picture in pictures:
                part = doc.part.related_parts[picture.get(qn('r:embed'))]
                actual.append(('IMAGE', hashlib.sha256(part.blob).hexdigest()))
            if not pictures:
                actual.append(('TEXT', ''.join(element.itertext(qn('w:t')))))
    expected = []
    manifest = charts()
    table = figure = 0

    def verified_caption(text, kind, ordinal):
        # Older DOCX files retain the full caption in print. A compact caption
        # is valid only with all original words and citations in the same object.
        short, description = caption_view(text)
        if description is None:
            return text
        if kind == "FIG":
            stored = doc.inline_shapes[ordinal-1]._inline.docPr.get("descr")
        else:
            prop = doc.tables[ordinal-1]._tbl.tblPr.find(qn("w:tblDescription"))
            stored = prop.get(qn("w:val")) if prop is not None else None
        if stored is None:
            return text
        if stored != description:
            raise ValueError(f"Solar description changed for {kind} {ordinal}")
        return short

    for index,line in enumerate(lines):
        kind = line[0]
        if kind == 'SHORT':
            if doc.sections[0].header.paragraphs[0].text.partition("\t")[0] != line[1]:
                raise ValueError("Running title changed")
        elif kind == 'TABLE':
            table += 1
            key=display_key(line[1],"TABLE")
            text=display_caption(line[1],key) if key else line[1]
            text=verified_caption(text,kind,table)
            caption = ('TEXT',f'Table {table}. {text}')
        elif kind == 'ROW':
            expected.append(tuple(line))
        elif kind == 'FIG':
            figure += 1
            caption=(display_caption(line[2],line[1])
                     if display_key(line[2]) or display_source_path(line[1]) else line[2])
            caption=verified_caption(caption,kind,figure)
            expected.extend([('IMAGE',manifest[line[1]]['sha256']),
                             ('TEXT',f'Figure {figure}. {caption}')])
        elif kind != 'END':
            expected.append(('TEXT',line[1]))
        if kind=='ROW' and (index+1 == len(lines) or lines[index+1][0]!='ROW'):
            expected.append(caption)
    if expected != actual:
        from itertools import zip_longest
        first = next(i for i,(a,b) in enumerate(zip_longest(expected,actual),1) if a!=b)
        raise ValueError(f"Rendered content differs from verified manuscript at item {first}")
    proof = job/'evidence-review.json'
    record = json.loads(proof.read_text(encoding='utf8'))
    record.update(render_sha256=sha(pending),rendered_items=len(actual))
    proof.write_text(json.dumps(record,indent=2),encoding='utf8')
