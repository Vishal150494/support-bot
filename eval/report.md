# Evaluation report

## Verified locally

The supported Python range is 3.11–3.13. The Stage 8 run on Windows passed Ruff and reported 97 passing tests and one AnyIO pytest deprecation warning. The browser smoke test used fake retrieval and model responses. It displayed a referenced answer and downloaded a PDF whose answer text and source URL were checked.

In a fresh local checkout, `poetry install --without ml` succeeded, Ruff passed, and pytest reported 97 passing tests with the same warning. An offline check used the preserved raw backup to exercise PDF parsing, cleaning, and chunking without a second live scrape. After fixing a Windows console encoding error in the cleaning summary, the isolated checkout produced 1,957 chunks from the backup.

For round 2, the locked installation succeeded in a fresh source folder. The preparation entry point parsed, cleaned, and produced 3,157 chunks from a copy of the current saved scrape with network calls disabled. Ruff passed and pytest reported 185 passed with one AnyIO deprecation warning in the working checkout.

## Round 2 retrieval

`poetry run python -m eval.run_retrieval --compare` used the existing local index. The revised hybrid search indexes article URL words and fuses the top 30 vector and keyword candidates when returning five results.

| Search | Hit rate at 1 | Hit rate at 3 | Hit rate at 5 |
| --- | ---: | ---: | ---: |
| Vector | 24/30 (80.0%) | 26/30 (86.7%) | 28/30 (93.3%) |
| Hybrid | 24/30 (80.0%) | 28/30 (93.3%) | 29/30 (96.7%) |

Hybrid is the shared default because it scored higher at rank 5. Vector missed `q01` (account-opening documents) and `q23` (adding a nominee). Hybrid missed `q27` (the meaning of expense ratio).

## Round 2 live answers before the readability changes

Rescored the saved `data/eval/answers-round2.json` with the original trial responses and the current chunk metadata. **29 of 30 answers cited an expected source** and **10 of 10 refusals had the expected reason**. Questions `q01` and `q22` now count because an alternate URL on a cited chunk is in the expected list. The review found that `q26` cites valid sources outside that question's expected list, so it remains the only automatic miss.

```sh
poetry run python -m eval.run_answers --report-only --output data/eval/answers-round2.json
```

The saved checkpoint was unchanged. This score measures the answers generated before item 3, the answer-readability changes. The report-only command makes no Gemini requests.

## Cloudflare backup trial

On 2027-01-02, Vishal's backup trial scored **29 of 30 answers citing an expected source** and **10 of 10 refusals with the expected reason**. `q26` was the only miss because its cited sources were outside that question's expected list.

## Round 2 export and browser checks

Rendered the guide with steps, options, and key figures and the rates table with long cells as PDF, Word, and PowerPoint. Inspected all three PDF pages, three Word pages, and twelve PowerPoint slides. LibreOffice rendered the Office files, and Poppler rasterized every page. The Word table repeated its header and continued one long row across the page break. No clipped or overlapping text was observed. Compared title hierarchy and styling with the approved sample PDF and presentation. Samples are in local `data/samples/`.

In a browser using fakes, a SIP question displayed a cited answer. A typed PDF request produced a downloadable file with the answer and its linked source. Live verification after the timeout and readability fixes is assigned to Vishal.

## Retrieval before round 2

On 2027-01-01, `poetry run python scripts/build_index.py load` verified the revised Colab metadata and rebuilt the Chroma collection with 3,157 chunks. `poetry run python -m eval.run_retrieval --compare` evaluated 30 answerable questions.

| Search | Hit rate at 1 | Hit rate at 3 | Hit rate at 5 |
| --- | ---: | ---: | ---: |
| Vector | 24/30 (80.0%) | 26/30 (86.7%) | 28/30 (93.3%) |
| Hybrid | 22/30 (73.3%) | 27/30 (90.0%) | 28/30 (93.3%) |

Both searches missed the same questions at rank 5.

- `q01` — What documents do I need to open a trading account online?
- `q23` — How do I add a nominee to my demat account?

Vector was the default at the time. Both modes tied at rank 5, and vector scored higher at rank 1. The better hit rate at rank 5 passed the 0.8 gate.

## Automatic answer and refusal results before round 2

Vishal ran `poetry run python -m eval.run_answers` in his terminal. Reporting again from the 40 saved results gave **26 of 30 answers citing an expected source** and **10 of 10 refusals with the expected reason**. The automatic answer check flagged `q01`, `q22`, `q23`, and `q30`. The reviewer findings below leave those scores unchanged. Live SIP export inspection remains pending.

## Reviewer reading

### q22 — How do I pledge shares to get margin?

Correct. It cites valid sources outside this question’s expected list.

> To pledge your holdings on the Kite app, tap the profile icon at the top right, scroll down and tap Portfolio under Console, then tap Pledge.
>
> Select the holdings you want to pledge, edit the quantities or choose all quantities, and tap Continue.
>
> Agree to the terms of service, tap Submit, enter the OTP received on your phone or email, and tap Verify.
>
> On the web, log in to Console, click Portfolio and then Holdings, and click Pledge holdings.
>
> Select holdings, edit quantities or choose all, click Continue, agree to the terms, submit, and enter the OTP to verify.
>
> You can pledge securities between 8 AM and 5 PM on trading days.

Sources cited in the saved answer. <https://support.zerodha.com/category/console/portfolio/pledging/articles/how-do-i-authorise-my-pledge-request-on-cdsl-portal>

### q30 — What are the KYC requirements for investing in the securities market?

Correct. It cites valid sources outside this question’s expected list.

> KYC stands for Know Your Customer and is a customer identification process used during the account opening process with a financial entity to establish an investor's identity and address.
>
> It requires relevant supporting documents such as a prescribed photo ID (e.g., PAN card, Passport, or Aadhaar) and address proof.
>
> In-Person Verification (IPV) is also part of the process.
>
> KYC compliance is mandatory under the Prevention of Money Laundering Act, 2002 and Rules framed thereunder.
>
> A standard Account Opening form is divided into Part I for basic uniform KYC details prescribed by the Central KYC registry and Part II for additional KYC information sought by the specific financial intermediary.

Sources cited in the saved answer. <https://www.amfiindia.com/investor/become-mf-distributor?zoneName=HowtoInvestInMF> · <https://www.amfiindia.com/investor/become-mf-distributor?zoneName=KnowYourCustomer>

### q01 — What documents do I need to open a trading account online?

Wrong refusal. The saved refusal reason was `not_in_knowledge_base`.

> I couldn’t answer that from the available support sources.

### q23 — How do I add a nominee to my demat account?

Incomplete. It misses the main online steps for adding a nominee.

> You can add a nominee online for your Zerodha account, or check existing nominees by visiting console.zerodha.com/account/nominee.
>
> For NSDL Zerodha accounts, you can add nominees by downloading and filling out the nomination form and couriering the filled form to the Zerodha office.
>
> For joint accounts, all account holders must sign the nomination form and courier it to the Zerodha Customer Support Centre.
>
> Non-individual account holders cannot add a nominee.
>
> There are no charges for adding the nominee for the first time.

Sources cited in the saved answer. <https://support.zerodha.com/category/mutual-funds/features-on-coin/others-coin/articles/nomination-mutual-funds> · <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/add-modify-nominees-in-zerodha-nsdl-demat-account> · <https://support.zerodha.com/category/your-zerodha-account/account-modification-and-segment-addition/account-modification/articles/nominee-addition-error>

### q29 — What is SCORES and how do I file a complaint against a broker?

Passed automatically but gave the wrong filing address. The reviewer noted that SEBI closed `www.scores.gov.in` to new complaints in March 2024 and identified `scores.sebi.gov.in` as the current portal.

> SCORES is an online platform designed to facilitate complainants to lodge their complaints pertaining to securities market against listed companies, SEBI registered intermediaries and Market Infrastructure Institutions.
>
> It serves as a facilitative platform for investors to get redressal of their grievances from the concerned entity.
>
> First, the complainant needs to approach the Stock Exchange or Intermediary for the resolution of the complaint.
>
> If the complainant is not satisfied with the resolution provided, they can file a complaint on SCORES by visiting `https://www.scores.gov.in`.
>
> To file a complaint, every new user has to click "Register here" and register, then click "Login here" with their credentials, enter the complaint details, and click 'submit'.
>
> The status of the complaint can be traced online.

Sources cited in the saved answer. <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> · <https://www.sebi.gov.in/sebi_data/faqfiles/feb-2024/1706788568782.pdf>

### q16 — How do I apply for a buyback?

The answer says only the tender-offer method is currently used, then gives instructions for an open-market buyback. The reviewer found the same contradiction on the source page.

> Companies currently use only the tender offer method for buybacks, where the company makes an offer to buy back its stocks at a specific offer price.
>
> For dematerialised shares, you can tender your shares through your respective stock broker during the normal trading hours of the secondary market by indicating the details of the equity shares to be tendered.
>
> If your shares are pledged, you must unpledge them before tendering them in the buyback.
>
> For physical shares, you must approach your respective stock broker with a complete set of documents for verification, and ensure the broker enters your bid in the electronic platform before the closing date.
>
> For an open market buyback, you do not need to submit a separate application, and can instead participate by selling your shares on Kite during the buyback period, such as by placing a sell limit order at the buyback price announced by the company.

Sources cited in the saved answer. <https://support.zerodha.com/category/console/corporate-actions/buyback/articles/buyback> · <https://www.sebi.gov.in/sebi_data/faqfiles/apr-2025/1745562493117.pdf> · <https://support.zerodha.com/category/console/corporate-actions/buyback/articles/open-market-buyback>

## Vector retrieval diagnostics before round 2

The tables show the first ten results from each local top-50 vector search. Expected-source ranks include alternate URLs. The excerpts are the first 100 characters of each stored chunk, with line breaks shown as ↵.

### q01 — What documents do I need to open a trading account online?

The expected article, `what-documents-do-i-need-to-open-an-account`, first appears as an alternate URL at rank **21**.

| Rank | Score | Title | Source address | First 100 characters |
| ---: | ---: | --- | --- | --- |
| 1 | 0.6470 | Can I open a trading account without opening a demat account? | <https://support.zerodha.com/category/account-opening/resident-individual/ri-online/articles/i-want-to-open-only-a-trading-account-without-a-demat-account-is-it-possible> | No, you cannot open a trading account without ↵ opening a demat account ↵ for the following reasons: ↵ You |
| 2 | 0.6303 | Do I need to send physical documents for online account opening? | <https://support.zerodha.com/category/account-opening/resident-individual/ri-online/articles/should-i-send-any-documents-if-i-open-my-account-online> | No, you do not need to send any physical documents if you ↵ open your Zerodha account online. ↵ The enti |
| 3 | 0.6014 | How to open a trading account for PMS/AIF/FPI in Zerodha? | <https://support.zerodha.com/category/account-opening/company-partnership-and-huf-account-opening/company/articles/trading-account-for-pms-aif-fpi> | of demat account: Your custodian will provide the pool account details. ↵ Proof of bank account: Your  |
| 4 | 0.5991 | FAQ - General | <https://www.sebi.gov.in/sebi_data/faqfiles/nov-2024/1730960998220.pdf> | 2. Is it necessary to give Power of Attorney (PoA)? ↵ Power of Attorney is not mandatory for opening a |
| 5 | 0.5953 | How to open a trading account for PMS/AIF/FPI in Zerodha? | <https://support.zerodha.com/category/account-opening/company-partnership-and-huf-account-opening/company/articles/trading-account-for-pms-aif-fpi> | You can open a Zerodha trading account for a SEBI-registered PMS (Portfolio Management Service), AIF |
| 6 | 0.5948 | What are the documents required to open a corporate account? | <https://support.zerodha.com/category/account-opening/company-partnership-and-huf-account-opening/company/articles/how-to-open-a-corporate-account-for-a-private-or-public-company> | The brokerage charges for Institutional accounts (PMS/AIF/FPI) differ from the regular Non-Individua |
| 7 | 0.5875 | What documents are required to open an account for a trust at Zerodha? | <https://support.zerodha.com/category/account-opening/company-partnership-and-huf-account-opening/company/articles/trust-account> | Trust accounts can only be opened offline, unlike resident individual accounts that can be opened on |
| 8 | 0.5811 | What are the best practices for securing a trading account? | <https://support.zerodha.com/category/trading-and-markets/general-kite/login-credentials-of-trading-platforms/articles/best-practices-to-secure-trading-account> | The best practices for securing a trading account are as follows: ↵ Never share the login ID, password |
| 9 | 0.5777 | Minor account FAQs | <https://support.zerodha.com/category/account-opening/minor/minor-online/articles/minor-account-faqs> | What documents are required to open a minor account online? ↵ A ↵ minor account can be opened online or  |
| 10 | 0.5692 | What are the documents required to open a society account? | <https://support.zerodha.com/category/account-opening/company-partnership-and-huf-account-opening/company/articles/documents-required-for-society-account> | Society accounts can only be opened offline, unlike resident individual accounts that can be opened  |

### q23 — How do I add a nominee to my demat account?

Both expected article keys first appear at rank **6**. `add-nominee-online-zerodha` is the primary URL and `how-do-i-add-a-nominee-to-my-zerodha-demat-account` is an alternate.

| Rank | Score | Title | Source address | First 100 characters |
| ---: | ---: | --- | --- | --- |
| 1 | 0.8309 | How to add a nominee for mutual fund holdings on Coin? | <https://support.zerodha.com/category/mutual-funds/features-on-coin/others-coin/articles/nomination-mutual-funds> | Did you know? ↵ If a nominee has already been added to the demat account, please ignore any communicat |
| 2 | 0.7881 | Why is the error "Nominee addition cannot be processed online for your account. Please initiate request offline." displayed? | <https://support.zerodha.com/category/your-zerodha-account/account-modification-and-segment-addition/account-modification/articles/nominee-addition-error> | You see the error ↵ Nominee addition cannot be processed online for your account. Please initiate requ |
| 3 | 0.7834 | How to add or modify nominees in my NSDL Zerodha demat account? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/add-modify-nominees-in-zerodha-nsdl-demat-account> | You can add or modify nominees in your NSDL Zerodha demat account by couriering the required forms t |
| 4 | 0.7581 | How to add a nominee for mutual fund holdings on Coin? | <https://support.zerodha.com/category/mutual-funds/features-on-coin/others-coin/articles/nomination-mutual-funds> | You do not need to add a separate nominee for your mutual fund holdings on Coin. Your demat account  |
| 5 | 0.7473 | How to add another nominee, update an existing nominee's details, or remove a nominee? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/update-modify-nominee-details> | send an ↵ email to your nominees. ↵ If your nominee is a minor, provide the guardian's details and ID pr |
| 6 | 0.7364 | How to add a nominee to the Zerodha account? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/add-nominee-online-zerodha> | You can add nominees to your Zerodha account online if your mobile number is linked to Aadhaar. You  |
| 7 | 0.6922 | Why has the exchange or depository sent an email asking to add a nominee to the Zerodha account? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/nominee-email-from-exchange-depositories> | As per the SEBI circular ↵ (WEB), ↵ exchanges and depositories ↵ (PDF) ↵ must ask clients to opt-in or out o |
| 8 | 0.6879 | FAQs for Fixed Deposits on Coin | <https://support.zerodha.com/category/mutual-funds/fixed-deposits/coin-fd/articles/fd-coin-faqs> | 20. Can I add or change a nominee? ↵ Adding a nominee is optional during the initial investment proces |
| 9 | 0.6851 | How to add a nominee to the Zerodha account? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/add-nominee-online-zerodha> | to your account within 2 working days. ↵ If ↵ the ↵ Invalid Pincode ↵ error is displayed while completing th |
| 10 | 0.6792 | How to add another nominee, update an existing nominee's details, or remove a nominee? | <https://support.zerodha.com/category/your-zerodha-account/nomination-process/articles/update-modify-nominee-details> | You can ↵ add a nominee online ↵ if your mobile number is linked to your Aadhaar and you have not added  |

### q29 — What is SCORES and how do I file a complaint against a broker?

The expected SCORES FAQ, `1730356475310.pdf`, first appears at rank **1**.

| Rank | Score | Title | Source address | First 100 characters |
| ---: | ---: | --- | --- | --- |
| 1 | 0.7160 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | SECTION: I (FAQ for Investors) ↵ 1. What is SCORES? ↵ SCORES is an online platform designed to facilitat |
| 2 | 0.6921 | FAQs on Commodity Derivatives | <https://www.sebi.gov.in/sebi_data/faqfiles/feb-2024/1706788568782.pdf> | 72. What is the complaint resolution system to redress the investor grievances? ↵ Investors can seek r |
| 3 | 0.6844 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | complaint? ↵ If complainants are not satisfied with the disposal of their complaints on SCORES, then ↵ t |
| 4 | 0.6778 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | 3. Which are the matters that cannot be considered as complaints on SCORES? ↵ a. Complaint not pertain |
| 5 | 0.6753 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | 6. Where can the entities access the complaints lodged against them on SCORES? ↵ Entities can login to |
| 6 | 0.6749 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | To become a registered user of SCORES, complainant can click on “Sign in/Sign up” ↵ appearing on the h |
| 7 | 0.6682 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | Review stage? ↵ Yes, Designated Body can seek clarification from the complainant through SCORES ↵ by cli |
| 8 | 0.6681 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | 2. What are the issues on which complaint may filed on SCORES? ↵ Complaints arising out of issues that |
| 9 | 0.6640 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | 5. Is there any time line for lodging complaint on SCORES? ↵ In order to enhance ease, speed and accur |
| 10 | 0.6636 | FAQ on Investor Grievances-SCORES | <https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf> | 27. Can complaints be lodged through Mobile App? ↵ Complainants can also lodge complaints through SCOR |

## Final corpus

Counts verified on 2027-01-01 after the reviewer-requested offline rebuild. Each retained chunk is attributed to its first source.

| Source | Documents | Chunks |
| --- | ---: | ---: |
| Zerodha | 1,459 | 2,354 |
| AMFI | 23 | 153 |
| SEBI | 14 | 650 |
| Total | 1,496 | 3,157 |

The rebuild excluded seven undated Zerodha records and four SEBI documents intended for other audiences. It collapsed 246 identical copies, retaining alternate URLs on 207 chunks. All 42 eval source keys are represented. The output has zero identical copies, zero question-only chunks, and nine chunks under 100 characters. Eight have no neighbour in their document. The remaining piece has 39 characters and its neighbour has 1,998, so the combination exceeds the 2,000-character content budget.

The revised chunks SHA-256 is `e43bd1cdffa297f608a9d61036fef7623f2cd339d38ff3d41b947f02067719e7`. The notebook embeds the title, a newline, and the chunk text. Chroma stores the chunk text alone as the document.

## Zerodha references

Reviewed 20 examples from the saved articles. The comma case in the Kite Connect FAQ was a field in an error message. It keeps its line break without becoming a heading. The examples below show the excerpts before and after joining, with ↵ representing the original line break.

| Article | Before | After |
| --- | --- | --- |
| `buyback` | See ↵ How to apply for Buyback through the open market? | See How to apply for Buyback through the open market? |
| `impact-of-bonus-issue-on-equity-futures-options` | see ↵ How to clear the Kite app data? | see How to clear the Kite app data? |
| `how-do-i-withdraw-money-from-my-trading-account` | visit ↵ How much time does it take to process a withdrawal request? | visit How much time does it take to process a withdrawal request? |
| `how-to-transfer-shares-from-my-zerodha-demat-account-to-another-demat-account` | see, ↵ How to transfer shares from the Zerodha account using CDSL Easiest? | see, How to transfer shares from the Zerodha account using CDSL Easiest? |
| `kite-app-order-window` | and ↵ What does Day, Immediate and Minutes Validity mean? | and What does Day, Immediate and Minutes Validity mean? |

The official consolidated SEBI regulations cover Base Expense Ratio. AMFI's expense-ratio page still describes the previous regulatory framework. [SEBI consolidated regulations](https://www.sebi.gov.in/legal/regulations/oct-2026/securities-and-exchange-board-of-india-mutual-funds-regulations-2026-last-amended-on-october-10-2026-_105356.html) · [AMFI expense-ratio page](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio)
