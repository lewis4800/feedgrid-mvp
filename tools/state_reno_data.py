#!/usr/bin/env python3
"""2026 state data for the 51-jurisdiction (50 states + DC) home renovation
cost, contractor bid & ROI pSEO calculator pages.

Per state (50 states + DC):
  division      U.S. Census division key — maps to the 2025 Zonda / JLC Cost
                vs. Value regional tables below (job cost + share recouped)
  city          RSMeans City Cost Index city used for the state, or None when
                the state is not separately surveyed (then the Census-division
                average of the Q4 2025 Gordian/RSMeans CCI cities is used)
  cost_idx      RSMeans City Cost Index total (national average = 1.000),
                Gordian RSMeans Data, Quarterly Construction Cost Insights
                Report Q4 2025 (November 2025), Table "City Cost Index"
  mat_idx       RSMeans material index for the same city / division average
  labor_idx     RSMeans installation (labour) index for the same city / division
  home          median value of owner-occupied housing units, 2025 ACS 1-year
                estimate, Table B25077 (reused from state_mortgage_data.py)
  sales_rate    2026 state sales tax rate, percent (Tax Foundation, State and
                Local Sales Tax Rates as of January 1, 2026; Hawaii and New
                Mexico and South Dakota are broad-based gross receipts /
                sales-tax-equivalent rates)
  reno_tax_rate the rate the state-page calculator applies to a residential
                remodel contract (equals sales_rate except Hawaii 4.5 = GET 4%
                + 0.5% county surcharge, and South Dakota 2.0 = contractor's
                excise tax on gross receipts)
  sales_mode    materials | full | none — what the state tax applies to on a
                residential remodel:
                  materials  contractor buys materials as the consumer and
                             pays the tax; labour / the invoice is not taxed
                  full       tax applies to the whole contract (gross receipts
                             or retail sales tax on construction)
                  none       no state sales tax (AK, DE, MT, NH, OR)
  sales_note    1-2 sentences: how the state taxes a residential remodel
  license_label short label for the state contractor-licensing rule
  license_note  1-2 sentences: the agency and the main threshold / bond
  watch         1 sentence: what to check before signing, paying or permitting
  faq_q / faq_a state-specific FAQ (question + answer; placeholders {index},
                {labor}, {mat}, {home}, {minor}, {major}, {bath}, {full},
                {recoup}, {sales}, {allin}, {budget}, {roi}, {division})
  src_name / src_url  official state agency page

Renovation sales-tax treatment and contractor licensing checked 20 December
2026 against the Tax Foundation 2026 sales-tax table, state revenue-department
contractor guides (compiled via settlejob.com "Do contractors charge sales tax
on labor? All 50 states", November 2026), and the licensing agencies linked in
src_url (cross-checked against the VortechPro 50-state + DC home improvement
licence survey, December 2026, and state statutes named in the text).
"""
import state_mortgage_data as MD

# --------------------------------------------------------------------------- Cost vs. Value 2025
# Zonda / Journal of Light Construction, 2025 Cost vs. Value Report (38th
# annual, 18 September 2025) — national and regional average job cost, USD,
# and the share of cost recouped at resale (fraction).
# Projects: minor kitchen (midrange), major kitchen (midrange),
# bath (midrange), vinyl windows, asphalt roof, vinyl siding.
def _cvv(minor, minor_r, major, major_r, bath, bath_r, win, win_r, roof, roof_r, siding, siding_r):
    return {
        "minor": (minor, minor_r), "major": (major, major_r), "bath": (bath, bath_r),
        "win": (win, win_r), "roof": (roof, roof_r), "siding": (siding, siding_r),
    }


NATIONAL_CVV = _cvv(
    28458, 1.1290, 82793, 0.5090, 26138, 0.8000,
    22073, 0.7550, 31871, 0.6750, 17950, 0.9650,
)

REGION_CVV = {
    "new-england": _cvv(28936, 1.3430, 84000, 0.5040, 27559, 0.9050,
                        21922, 0.7120, 35701, 0.6260, 17590, 0.9270),
    "middle-atlantic": _cvv(31212, 1.0720, 89679, 0.4900, 30158, 0.7990,
                            23986, 0.6410, 37201, 0.5830, 21175, 0.9630),
    "south-atlantic": _cvv(28567, 1.0920, 81076, 0.5020, 25609, 0.7530,
                           21629, 0.8260, 32253, 0.6990, 16491, 0.9490),
    "east-north-central": _cvv(27005, 1.0120, 83113, 0.4820, 24910, 0.7090,
                               22054, 0.8130, 29253, 0.6920, 19139, 0.8040),
    "east-south-central": _cvv(27034, 1.0470, 77908, 0.5360, 23409, 0.8510,
                               20328, 0.7040, 25939, 0.8100, 14596, 0.7730),
    "west-north-central": _cvv(27880, 0.9450, 80850, 0.5890, 26879, 0.7680,
                               22781, 0.6990, 30693, 0.5420, 18907, 0.8130),
    "west-south-central": _cvv(26762, 1.1730, 77742, 0.5120, 22995, 0.8100,
                               20171, 0.7060, 27116, 0.6810, 16542, 0.9990),
    "mountain": _cvv(28490, 1.1030, 81538, 0.4930, 24920, 0.6940,
                     21165, 0.7960, 28475, 0.7170, 16979, 1.0720),
    "pacific": _cvv(29728, 1.2910, 86480, 0.5720, 27710, 0.9100,
                    23819, 0.8530, 36391, 0.7620, 18507, 1.0040),
}

DIVISION_LABEL = {
    "new-england": "New England",
    "middle-atlantic": "Middle Atlantic",
    "south-atlantic": "South Atlantic",
    "east-north-central": "East North Central",
    "west-north-central": "West North Central",
    "east-south-central": "East South Central",
    "west-south-central": "West South Central",
    "mountain": "Mountain",
    "pacific": "Pacific",
}

# --------------------------------------------------------------------------- RSMeans City Cost Index Q4 2025
# Gordian RSMeans Data, Quarterly Construction Cost Insights Report, Q4 2025
# (November 2025) — City Cost Index: (total weighted average, material, installation).
# National average (30-city) = 1.000.
CCI_CITY = {
    "Boston": (1.162, 1.054, 1.329),
    "New York": (1.287, 1.029, 1.685),
    "Philadelphia": (1.144, 1.013, 1.347),
    "Pittsburgh": (1.058, 1.065, 1.045),
    "Buffalo": (1.071, 1.065, 1.081),
    "Chicago": (1.192, 1.005, 1.482),
    "Cincinnati": (0.943, 1.021, 0.823),
    "Cleveland": (0.966, 0.987, 0.933),
    "Columbus": (0.960, 1.013, 0.877),
    "Detroit": (1.007, 0.997, 1.023),
    "Indianapolis": (0.946, 1.003, 0.859),
    "Milwaukee": (1.035, 0.985, 1.111),
    "Kansas City": (1.007, 1.000, 1.017),
    "Minneapolis": (1.089, 1.000, 1.226),
    "St. Louis": (1.004, 0.994, 1.018),
    "Atlanta": (0.922, 1.029, 0.756),
    "Baltimore": (0.971, 1.056, 0.841),
    "Washington": (0.992, 1.058, 0.890),
    "Memphis": (0.901, 1.021, 0.715),
    "Nashville": (0.907, 1.024, 0.727),
    "Dallas": (0.859, 0.994, 0.652),
    "Houston": (0.853, 0.975, 0.663),
    "San Antonio": (0.847, 0.972, 0.655),
    "New Orleans": (0.888, 1.003, 0.710),
    "Denver": (0.946, 1.056, 0.777),
    "Phoenix": (0.934, 1.049, 0.755),
    "Los Angeles": (1.151, 1.028, 1.341),
    "San Diego": (1.137, 1.053, 1.267),
    "San Francisco": (1.288, 1.058, 1.643),
    "Seattle": (1.094, 1.034, 1.186),
}

# For states without an RSMeans city in the Q4 2025 report: equal-weighted
# average of the report's cities in the state's Census division.
CCI_DIVISION = {
    "new-england": (1.162, 1.054, 1.329),
    "middle-atlantic": (1.140, 1.043, 1.290),
    "south-atlantic": (0.962, 1.048, 0.829),
    "east-north-central": (1.007, 1.002, 1.015),
    "west-north-central": (1.033, 0.998, 1.087),
    "east-south-central": (0.904, 1.023, 0.721),
    "west-south-central": (0.862, 0.986, 0.670),
    "mountain": (0.940, 1.053, 0.766),
    "pacific": (1.168, 1.043, 1.359),
}


def R(name, abbr, slug, division, city, sales_rate, reno_tax_rate, sales_mode, sales_note,
      license_label, license_note, watch, faq_q, faq_a, src_name, src_url):
    m = MD.BY_ABBR[abbr]
    if city:
        ci, mi, li = CCI_CITY[city]
        idx_label = "%s metro" % city
    else:
        ci, mi, li = CCI_DIVISION[division]
        idx_label = "%s division average" % DIVISION_LABEL[division]
    return {
        "name": name, "abbr": abbr, "slug": slug,
        "division": division, "division_label": DIVISION_LABEL[division],
        "city": city, "idx_label": idx_label,
        "cost_idx": ci, "mat_idx": mi, "labor_idx": li,
        "home": m["home"],
        "sales_rate": sales_rate, "reno_tax_rate": reno_tax_rate, "sales_mode": sales_mode,
        "sales_note": sales_note,
        "license_label": license_label, "license_note": license_note, "watch": watch,
        "faq_q": faq_q, "faq_a": faq_a, "src_name": src_name, "src_url": src_url,
    }


STATES = [
    R("Alabama", "AL", "alabama", "east-south-central", None, 4.00, 4.00, "materials",
      "Alabama's state sales tax is 4% (counties and cities add 5.46% on average, 9.46% combined). A contractor buys building materials as the consumer and pays the tax on them; separately billed repair labour is not taxed, so the tax sits inside the bid rather than on the invoice.",
      "HBLB licence over $10,000",
      "The Alabama Home Builders Licensure Board (HBLB) licenses residential remodelling, repair and improvement work on existing homes above $10,000. Commercial work moves to the Alabama Licensing Board for General Contractors at $100,000 (Act 2024-277). Below $10,000 there is no state remodelling licence — local business licences apply.",
      "Ask for the HBLB licence number and a certificate of general liability and workers' comp cover; Alabama sets no statutory cap on deposits, so tie payments to completed work in a written contract.",
      "Does Alabama require a licence for a kitchen or bath remodel?",
      "Yes, once the job passes $10,000 in labour and materials: Alabama's Home Builders Licensure Board (HBLB) licenses residential remodelling and improvement work on existing homes, while commercial projects move to the General Contractors board at $100,000. Under $10,000 no state remodelling licence is required, but your city may still require a business licence and the work needs a building permit. On the {home} median Alabama home, a {minor} minor kitchen or {bath} bath remodel sits near or just above that line, so ask for the licence number and insurance certificate before signing.",
      "Alabama Home Builders Licensure Board", "https://hblb.alabama.gov/"),

    R("Alaska", "AK", "alaska", "pacific", None, 0.00, 0.00, "none",
      "Alaska has no state sales tax. Only some cities and boroughs levy a local sales tax (1.82% on average, up to 7.85%) that may reach construction materials — check the local rate where the job is.",
      "Registration + residential endorsement",
      "Every Alaska contractor must register with the Division of Corporations, Business and Professional Licensing; a general contractor who remodels homes also needs the residential contractor endorsement. Bonds run $25,000 for general contractors, $20,000 for residential-only and $10,000 for specialty contractors; handymen register for jobs up to $10,000.",
      "Alaska's registration is not an exam licence — check the registration number, the $20,000 residential bond and proof of liability and workers' comp cover, and remember that the state has no sales tax but a borough or city tax may apply to materials.",
      "Does Alaska license contractors, and does a remodel pay sales tax?",
      "Alaska registers every contractor through the Division of Corporations, Business and Professional Licensing and adds a residential contractor endorsement for home remodels; general contractors post a $25,000 bond ($20,000 residential-only) and carry liability and workers' comp cover. There is no state sales tax, but cities and boroughs such as Anchorage, Juneau and Sitka levy their own sales taxes that may apply to materials, so on the {home} median home budget for the local rate, not a state rate.",
      "Alaska Division of Corporations, Business and Professional Licensing — Construction Contractors",
      "https://www.commerce.alaska.gov/web/cbpl/ProfessionalLicensing/ConstructionContractors.aspx"),

    R("Arizona", "AZ", "arizona", "mountain", "Phoenix", 5.60, 5.60, "materials",
      "Arizona's state transaction privilege tax on contracting is 5.6% (local rates average 2.92%, 8.52% combined). For maintenance, repair, replacement and alteration (MRRA) work on a home the contractor pays tax on materials and does not bill prime-contracting TPT to the homeowner.",
      "ROC licence from $1,000",
      "The Registrar of Contractors (ROC) licenses residential contractors for any job of $1,000 or more in labour and materials, or any job that needs a permit; remodelers usually carry a general residential class or the matching specialty. Residential licensees pay into the Residential Contractors' Recovery Fund. Work under $1,000 with no permit is a handyman exemption.",
      "Check the ROC licence and the recovery-fund status before signing; an unlicensed contractor in Arizona cannot sue to collect (A.R.S. 32-1153) and unlicensed contracting is a class 1 misdemeanour, so a low unlicensed bid is not a bargain.",
      "What does an Arizona ROC licence cover on a remodel?",
      "The Arizona Registrar of Contractors licenses residential contractors once a job reaches $1,000 in labour and materials or needs a permit; remodelers carry a general residential class or the specialty that matches the work (cabinets, flooring, painting). Residential licensees contribute to the Residential Contractors' Recovery Fund, which can pay a homeowner on a judgment against a licensed contractor, and an unlicensed contractor cannot sue to collect. On the {home} median Arizona home, check the ROC number for both the {minor} minor kitchen and the {bath} bath bid.",
      "Arizona Registrar of Contractors", "https://roc.az.gov/"),

    R("Arkansas", "AR", "arkansas", "west-south-central", None, 6.50, 6.50, "materials",
      "Arkansas levies 6.5% state sales tax plus local rates averaging 2.96% (9.46% combined). Contractors pay the tax on materials as the consumer; repair of passive parts such as walls, doors, decks and drywall is not taxed, while mechanical or electrical repairs are.",
      "Home improvement licence over $2,000",
      "The Arkansas Contractors Licensing Board licenses residential home improvement work above $2,000 in labour and materials, either by specialty (38 classes, drywall to kitchen and bath) or as a Residential Remodeler that covers every specialty plus additions. Commercial work needs a licence at $50,000.",
      "Arkansas licenses residential remodelers at a low $2,000 threshold — verify the licence class covers the work in your contract and get a written contract with a payment schedule before any deposit.",
      "When does an Arkansas remodel need a licensed contractor?",
      "Arkansas requires a Home Improvement licence from the Arkansas Contractors Licensing Board for residential work over $2,000 in labour and materials, by specialty or as a Residential Remodeler; commercial projects need a licence from $50,000. That threshold is low enough that a {minor} minor kitchen or {bath} bath remodel on the {home} median Arkansas home falls inside the licensing system, so ask for the licence number and make sure the class matches the work.",
      "Arkansas Contractors Licensing Board",
      "https://labor.arkansas.gov/licensing/arkansas-contractors-licensing-board/"),

    R("California", "CA", "california", "pacific", "Los Angeles", 7.25, 7.25, "materials",
      "California's state sales tax is 7.25% (local district taxes bring the combined rate to about 8.99% on average). Construction labour is not taxed; the contractor pays sales tax on materials as the consumer and builds it into the bid (CDTFA Regulation 1521).",
      "CSLB licence from $1,000",
      "The Contractors State License Board (CSLB) licenses any job of $1,000 or more in labour and materials (since 2025 the under-$1,000 exemption also requires no permit and no employees), with a $25,000 contractor bond and Law & Business plus trade exams. Home improvement contracts follow Business and Professions Code 7159.",
      "California caps the down payment at the lesser of $1,000 or 10% of the contract, requires a written contract with a payment schedule under B&P 7159, and bars an unlicensed contractor from suing to collect (B&P 7031) — check the CSLB number and bond before you pay.",
      "What deposit can a California contractor ask for on a remodel?",
      "No more than $1,000 or 10% of the contract, whichever is less (Cal. Bus. & Prof. Code 7159.5). After that, payments must follow the schedule in the written contract and stay at or behind the value of work performed and materials delivered — a contractor with a performance and payment bond may be exempt from the cap. On the {home} median California home with the {index} regional cost index, a {minor} minor kitchen bid makes the 10% limit the binding one.",
      "California Contractors State License Board (CSLB)", "https://www.cslb.ca.gov/"),

    R("Colorado", "CO", "colorado", "mountain", "Denver", 2.90, 2.90, "materials",
      "Colorado's state sales tax is 2.9% and home-rule cities add their own (averaging 4.99%, 7.89% combined). Separately stated construction labour is not taxed; the contractor pays tax on materials as the consumer.",
      "Local licence only (no state licence)",
      "Colorado has no statewide general or home improvement contractor licence. Denver, Colorado Springs and most cities that issue building permits license contractors locally; electrical, plumbing and HVAC trades are licensed by the state through DORA's Division of Professions and Occupations.",
      "Because Colorado licenses at the city level, check the contractor's licence with the city building department that will issue your permit, and confirm insurance and workers' comp before any structural, electrical or plumbing-adjacent work.",
      "Does Colorado license home remodelers?",
      "No — Colorado has no state licence for general or home improvement contractors. Cities such as Denver and Colorado Springs license the contractors who pull their building permits, and electrical, plumbing and HVAC work is state-licensed through DORA's Division of Professions and Occupations. Ask which city permit the job needs on the {home} median Colorado home and check the contractor's registration there; the state sales tax is 2.9% plus local rates averaging 4.99%.",
      "Colorado Division of Professions and Occupations (DORA)", "https://dpo.colorado.gov/"),

    R("Connecticut", "CT", "connecticut", "new-england", None, 6.35, 6.35, "materials",
      "Connecticut's sales tax is 6.35% with no local add-on. Repair work on an owner-occupied home is not taxed; the contractor pays the tax on materials as the consumer and includes it in the bid. Landscaping and similar maintenance services are taxed.",
      "HIC registration",
      "The Department of Consumer Protection registers Home Improvement Contractors (HIC): the statute covers residential repair, remodelling and improvement work over $200, and DCP guidance requires registration once you bill more than $1,000 in home improvement work in 12 months. Registrants carry at least $20,000 liability cover and pay into the Home Improvement Guaranty Fund; salespeople are registered separately.",
      "Connecticut's HIC registration is the minimum: ask for the registration number and the $20,000 liability certificate, keep the 3-day cancellation notice attached to the contract, and note that the Guaranty Fund only helps with registered contractors.",
      "What is Connecticut's Home Improvement Contractor registration?",
      "Connecticut's Department of Consumer Protection registers Home Improvement Contractors for residential repair, remodelling and improvement work over $200 (registration is required once you charge more than $1,000 in home improvement work in a year). Registrants must carry at least $20,000 in general liability insurance, pay into the Home Improvement Guaranty Fund and use a written contract with a three-business-day cancellation notice; anyone selling the job needs a separate salesperson registration. On the {home} median Connecticut home a {minor} minor kitchen sits well inside the registration rule.",
      "Connecticut Department of Consumer Protection", "https://portal.ct.gov/dcp"),

    R("Delaware", "DE", "delaware", "south-atlantic", None, 0.00, 0.00, "none",
      "Delaware has no state sales tax. Every contractor pays a $75-a-year state business licence and a 0.6537% gross receipts tax on receipts above $100,000 a month; out-of-state contractors post a bond equal to 6% of a Delaware contract over $20,000.",
      "Business licence only (no state trade licence)",
      "Delaware has no state contractor or home improvement licence beyond a state business licence from the Division of Revenue. Electrical, plumbing and HVACR trades are licensed by the Division of Professional Regulation, and cities and towns add their own local requirements.",
      "Delaware has no state deposit cap and no state contractor board — confirm the business licence, check the local city licence where the job is, and for any out-of-state bidder note the 6% bond on contracts over $20,000.",
      "Does Delaware require a contractor licence, and is there sales tax on a remodel?",
      "Delaware issues no state contractor trade licence — every contractor simply holds a $75-a-year state business licence from the Division of Revenue (and pays a 0.6537% gross receipts tax above $100,000 a month in receipts), while electricians, plumbers and HVAC technicians are licensed by the Division of Professional Regulation. There is no state sales tax on materials or labour, so a {minor} minor kitchen bid on the {home} median Delaware home carries no state tax line — the cost index ({index}) is what moves the price.",
      "Delaware Division of Revenue", "https://revenue.delaware.gov/"),

    R("District of Columbia", "DC", "district-of-columbia", "south-atlantic", "Washington", 6.00, 6.00, "materials",
      "The District's sales tax is 6%. Real property maintenance such as janitorial or gutter cleaning is taxable, while construction and major repairs are not — the contractor pays sales tax on materials as the consumer and includes it in the bid.",
      "DLCP HIC licence from $300",
      "The DC Department of Licensing and Consumer Protection issues a Home Improvement Contractor basic business licence for residential contracts of $300 or more (repeat contracts with the same homeowner within 12 months count together). It requires a $25,000 surety bond, liability insurance, a criminal history report and at least one licensed home improvement salesperson.",
      "DC's HIC licence starts at $300 of contract value and needs a $25,000 bond — check the DLCP licence and bond, keep the contract and the 3-day cancellation notice, and remember that permits for structural work go through the DC building department.",
      "What licence does a DC home improvement contractor need?",
      "A Home Improvement Contractor basic business licence from the DC Department of Licensing and Consumer Protection for residential contracts of $300 or more (repeat contracts with the same owner within 12 months are added together). The licence carries a $25,000 surety bond, liability insurance, a police criminal history report and at least one licensed home improvement salesperson. On the {home} median DC home, the {minor} minor kitchen and {bath} bath bids both sit well above the $300 floor, so ask for the licence and bond number before signing.",
      "DC Department of Licensing and Consumer Protection (DLCP)", "https://dlcp.dc.gov/"),

    R("Florida", "FL", "florida", "south-atlantic", None, 6.00, 6.00, "materials",
      "Florida's state sales tax is 6% (county surtaxes average 0.98%, 6.98% combined). Repair or improvement of real property is not taxed to the homeowner; the contractor pays the tax to suppliers as the final consumer.",
      "DBPR licence for permitted work",
      "Florida has no separate home improvement licence, but remodelling that touches structure or needs a building permit requires a state-certified or registered contractor (building, residential or general) from the Construction Industry Licensing Board at DBPR. Since HB 735 (2021) cities and counties cannot license trades the state does not license; cosmetic work such as painting, flooring and cabinet refacing usually needs no state licence.",
      "For any permitted or structural work, verify the DBPR licence and that the permit is pulled in the contractor's name; Florida law (Fla. Stat. 489.126) requires a contractor who takes a deposit to start work within 90 days or refund it.",
      "Does a Florida remodel need a state-licensed contractor?",
      "Yes when the work touches structure or needs a building permit: Florida's Construction Industry Licensing Board at DBPR licenses state-certified and registered contractors (building, residential, general), and since HB 735 (2021) local handyman or painting licences cannot substitute. Cosmetic work such as painting, flooring or cabinet refacing usually needs no state licence. On the {home} median Florida home a {minor} minor kitchen can stay cosmetic, but any wall move, new circuit or plumbing run needs the DBPR licence and the permit in the contractor's name.",
      "Florida DBPR — Construction Industry Licensing Board",
      "https://www.myfloridalicense.com/DBPR/construction-industry/"),

    R("Georgia", "GA", "georgia", "south-atlantic", "Atlanta", 4.00, 4.00, "materials",
      "Georgia's state sales tax is 4% and local rates average 3.49% (7.49% combined). Repair and installation labour is exempt when it is separately stated on the invoice; the contractor pays tax on materials as the consumer.",
      "Residential-Basic licence",
      "The Georgia State Licensing Board for Residential and General Contractors issues a Residential-Basic licence for residential construction and remodelling (Residential-Light Commercial or General Contractor for larger commercial work). Specialty trades such as painting, flooring and cabinets sit outside the licence, though a specialty contractor can take related work only up to the greater of $10,000 or 25% of the job.",
      "Georgia's residential licensing board sits in the Secretary of State's Professional Licensing Boards Division — check the licence class online, and remember that electrical, plumbing and HVAC are licensed separately.",
      "When does a Georgia remodel need a Residential-Basic licence?",
      "Georgia's State Licensing Board for Residential and General Contractors issues the Residential-Basic licence for residential construction and remodelling work; specialty trades such as painting, flooring and cabinets are outside the licence, though specialty contractors can take related work only up to the greater of $10,000 or 25% of the job. On the {home} median Georgia home, a {major} major kitchen involves several trades and needs the licence checked; electrical, plumbing and HVAC are licensed separately by the state.",
      "Georgia Secretary of State — State Licensing Board for Residential and General Contractors", "https://sos.ga.gov/"),

    R("Hawaii", "HI", "hawaii", "pacific", None, 4.00, 4.50, "full",
      "Hawaii taxes the contractor's gross income with the General Excise Tax: 4% state plus the 0.5% county surcharge (4.5% effective), applied to the whole contract including labour and usually passed on to the homeowner. Materials can be bought at the 0.5% wholesale rate with a resale certificate.",
      "Contractor licence over $1,500",
      "The Hawaii Contractors License Board (DCCA/PVL) licenses any job over $1,500 in labour and materials, or any job that needs a building permit (HRS 444-2). Licensing takes documented experience, the board's exams and proof of financial responsibility; remodellers usually hold a B General Building or matching C specialty licence.",
      "Hawaii is one of the few states that taxes the whole remodel contract (GET 4.5% including the county surcharge) rather than only materials — budget the tax on the full bid, and verify the contractor's licence class covers the work.",
      "Does Hawaii charge tax on the full remodel contract?",
      "Yes. Hawaii has no sales tax; contractors pay the General Excise Tax on gross income at 4% plus the 0.5% county surcharge (4.5% effective), applied to the whole contract including labour and normally passed on to the homeowner. Materials bought at wholesale with a resale certificate carry only 0.5% GET. On the {home} median Hawaii home a {minor} minor kitchen therefore carries GET on the full price, not just on materials — the calculator applies {sales}% to the whole bid.",
      "Hawaii Department of Commerce and Consumer Affairs — Contractors License Board",
      "https://cca.hawaii.gov/pvl/boards/contractor/"),

    R("Idaho", "ID", "idaho", "mountain", None, 6.00, 6.00, "materials",
      "Idaho's state sales tax is 6% (local rates are negligible, 6.03% combined). Contractors who repair or improve real property do not charge sales tax on labour; they pay tax on materials as the end consumer.",
      "Contractor registration over $2,000",
      "The Idaho Division of Occupational and Professional Licenses requires contractor registration (no exam) once a project tops $2,000, with $300,000 in general liability insurance and workers' comp for employees; registration renews yearly. Electrical, plumbing and HVAC work is licensed separately.",
      "Idaho's contractor registration is an insurance-and-bond check, not an exam — confirm the registration number and the $300,000 liability certificate before the first payment.",
      "What contractor registration does Idaho require for a remodel?",
      "Idaho's Division of Occupational and Professional Licenses requires contractor registration for any project over $2,000, with $300,000 in general liability insurance plus workers' comp for employees and a yearly renewal; there is no exam. Electrical, plumbing and HVAC work is licensed separately. On the {home} median Idaho home a {minor} minor kitchen clears the $2,000 line, so ask for the registration number and certificate of insurance before the deposit.",
      "Idaho Division of Occupational and Professional Licenses (DOPL)", "https://dopl.idaho.gov/"),

    R("Illinois", "IL", "illinois", "east-north-central", "Chicago", 6.25, 6.25, "materials",
      "Illinois' state sales tax is 6.25% (local rates average 2.71%, 8.96% combined). Labour and services to real property are not taxed; the contractor pays use tax on materials as the consumer and builds it into the bid.",
      "No state GC licence (roofers state-licensed)",
      "Illinois has no state home improvement or general contractor licence; only roofers are licensed by the state (IDFPR). Chicago licenses general contractors for permitted work and many suburbs require contractor registration, so the city that issues the permit sets the rule. Electrical, plumbing and HVAC are licensed locally.",
      "Check the city or village where the job is: Chicago and most suburbs license or register the contractor who pulls the permit, and a roofer must hold the state IDFPR roofing licence.",
      "Does Illinois license general contractors?",
      "No — Illinois has no state general contractor or home improvement licence; the state licenses roofers only, through IDFPR. Chicago licenses general contractors for permitted work and most suburbs register contractors, so the city or village that issues the permit sets the rule, and plumbing, electrical and HVAC are licensed locally. On the {home} median Illinois home a {minor} minor kitchen still needs the local permit and the contractor's city registration, while the 6.25% state sales tax (plus local, 8.96% average) applies to materials only.",
      "Illinois Department of Financial and Professional Regulation (IDFPR)", "https://idfpr.illinois.gov/"),

    R("Indiana", "IN", "indiana", "east-north-central", "Indianapolis", 7.00, 7.00, "materials",
      "Indiana's state sales tax is 7% with no local add-on. Separately stated installation labour is not taxed; the contractor pays tax on materials as the consumer in a lump-sum contract (on time-and-materials the contractor collects tax on the materials line).",
      "No state licence (local permits)",
      "Indiana has no state home improvement or general contractor licence. Indianapolis and other cities license contractors who pull permits, and plumbing, electrical and HVAC are licensed by local authorities.",
      "Ask which city permit the job needs and whether that city licenses the contractor; Indiana sets no state deposit cap, so tie payments to completed work in a written contract.",
      "Does Indiana require a licence for a home remodel?",
      "Indiana has no state home improvement or general contractor licence; cities such as Indianapolis license contractors who pull permits, and plumbing, electrical and HVAC work is licensed locally. On the {home} median Indiana home a {minor} minor kitchen needs the local permit for any electrical or plumbing change, and the 7% state sales tax applies to materials while separately stated labour is not taxed.",
      "Indiana Professional Licensing Agency", "https://www.in.gov/pla/"),

    R("Iowa", "IA", "iowa", "west-north-central", None, 6.00, 6.00, "materials",
      "Iowa's state sales tax is 6% (local rates average 0.94%, 6.94% combined). Remodelling and new construction are exempt from sales tax on labour, while repair work by listed trades (carpentry, painting, plumbing, electrical) is taxable — the line between repair and remodel matters here. The contractor pays tax on materials.",
      "Contractor registration ($2,000+/yr)",
      "Iowa's Department of Inspections, Appeals, and Licensing requires contractor registration once a contractor earns $2,000 or more a year in construction; the fee is $50 with no exam. Electrical, plumbing and HVAC are licensed by state boards.",
      "Iowa's registration is a $50 no-exam filing — still ask for the registration number, and make sure the contract describes the work as a remodel or improvement rather than a repair, because Iowa taxes repair labour but exempts remodelling labour.",
      "Is remodeling labour taxable in Iowa?",
      "No — remodelling and new construction are exempt from Iowa sales tax on labour, while repair work by listed trades (carpentry, painting, plumbing, electrical) is taxable even on homes. The contractor pays sales tax on materials either way. That distinction matters on the {home} median Iowa home: a {minor} minor kitchen with new cabinets and counters is a remodel, while replacing a broken fixture is a taxable repair.",
      "Iowa Department of Inspections, Appeals, and Licensing (DIAL)", "https://dial.iowa.gov/"),

    R("Kansas", "KS", "kansas", "west-north-central", None, 6.50, 6.50, "materials",
      "Kansas' state sales tax is 6.5% (local rates average 2.19%, 8.69% combined). Labour to repair or remodel a residence is exempt; labour on commercial property is taxable, and appliance repair is taxable even at home. The contractor pays tax on materials as the final consumer.",
      "No state licence (local permits)",
      "Kansas has no state home improvement or general contractor licence. Johnson County, Wichita and other local governments license contractors, mostly for permitted work; electrical, plumbing and HVAC are licensed locally.",
      "Kansas has no state contractor board — check the contractor with the city or county that issues the permit, and confirm whether the work is classified as a residential remodel (labour exempt) rather than a repair.",
      "Does Kansas tax labour on a residential remodel?",
      "No. Kansas exempts labour to repair or remodel a residence from sales tax, although appliance repair is always taxable and labour on commercial property is taxed; the contractor pays sales tax on materials as the final consumer. Kansas also has no state contractor licence — local governments such as Johnson County and Wichita license contractors for permitted work. On the {home} median Kansas home a {minor} minor kitchen therefore pays the 6.5% state rate (8.69% with local) on materials only.",
      "Kansas Department of Revenue", "https://www.ksrevenue.gov/"),

    R("Kentucky", "KY", "kentucky", "east-south-central", None, 6.00, 6.00, "materials",
      "Kentucky's state sales tax is 6% with no local add-on. Repairs to real property are not taxable (since 2023 some services such as landscaping, janitorial and pest control are); the contractor pays tax on materials as the consumer.",
      "No state GC licence (trades licensed)",
      "Kentucky has no state general contractor or home improvement licence. The Department of Housing, Buildings and Construction licenses electrical, plumbing and HVAC contractors only; other contractors register their business locally. Cities and counties may require their own licences.",
      "Kentucky's state licensing covers only electrical, plumbing and HVAC — for the rest, check the local city or county business licence and the state trade licences of the subcontractors.",
      "Does Kentucky license remodeling contractors?",
      "Kentucky has no state general contractor or home improvement licence; the Department of Housing, Buildings and Construction licenses only electrical, plumbing and HVAC contractors, and other contractors register their business with the state Department of Revenue and the local city or county. On the {home} median Kentucky home a {minor} minor kitchen is therefore checked at the local level, and the 6% state sales tax applies to materials while repair labour is not taxable.",
      "Kentucky Department of Housing, Buildings and Construction", "https://dhbc.ky.gov/"),

    R("Louisiana", "LA", "louisiana", "west-south-central", "New Orleans", 5.00, 5.00, "materials",
      "Louisiana's state sales tax is 5% and local parish rates average 5.11% (10.11% combined — the highest combined rate in the U.S.). Labour to repair real property is generally not subject to state sales tax; the contractor pays tax on materials as the consumer, and parish taxes vary.",
      "Home improvement registration ($7,500+)",
      "The Louisiana State Licensing Board for Contractors (LSLBC) requires home improvement registration for work on existing homes valued at $7,500 or more; once a residential job exceeds $50,000 a residential building contractor licence applies. Commercial work needs a licence at $50,000, and mould remediation is licensed from $7,500.",
      "Louisiana's LSLBC registration starts at $7,500 on an existing home — verify the registration and the licence that matches the job size, and budget the parish sales tax (local rates average 5.11% on top of the 5% state rate).",
      "When does a Louisiana remodel need a licensed contractor?",
      "The Louisiana State Licensing Board for Contractors requires home improvement registration for work on an existing home valued at $7,500 or more, and a residential building contractor licence once the job passes $50,000; commercial work needs a licence from $50,000. On the {home} median Louisiana home, both a {minor} minor kitchen and a {bath} bath remodel cross the registration line, so ask for the LSLBC number and check the parish sales tax rate (locals average 5.11% on top of the 5% state rate).",
      "Louisiana State Licensing Board for Contractors", "https://lslbc.gov/"),

    R("Maine", "ME", "maine", "new-england", None, 5.50, 5.50, "materials",
      "Maine's state sales tax is 5.5% with no local add-on. Repair of real property is a construction contract — the contractor does not add sales tax to the bill but pays tax on materials as the final user.",
      "No state licence (written contract over $3,000)",
      "Maine has no state general contractor or home improvement licence; town and city licensing and the building permit govern the work. Maine's Home Construction Contracts Act requires a written contract for residential jobs over $3,000. Plumbers and electricians are state-licensed, and fuel work through the Maine Fuel Board.",
      "Maine's milepost is the written contract: the Home Construction Contracts Act requires one for residential jobs over $3,000, so insist on it, and check the local code enforcement officer for the permit.",
      "Does Maine require a written contract for a remodel?",
      "Yes — Maine's Home Construction Contracts Act requires a written contract for residential construction and remodelling jobs over $3,000. Maine does not license general contractors or home remodelers at the state level; towns handle licensing and permits, while plumbers and electricians are licensed by the state. On the {home} median Maine home a {minor} minor kitchen is well over the $3,000 line, so a written contract is mandatory, and the 5.5% state sales tax applies to materials only.",
      "Maine Department of Professional and Financial Regulation", "https://www.maine.gov/pfr/professionallicensing/"),

    R("Maryland", "MD", "maryland", "south-atlantic", "Baltimore", 6.00, 6.00, "materials",
      "Maryland's sales tax is 6% with no local add-on. Real property repair is not a taxable service; the contractor pays sales tax on materials used on real estate and includes it in the bid.",
      "MHIC licence (no dollar floor)",
      "The Maryland Home Improvement Commission (MHIC) licenses home improvement contractors for work on existing residential buildings with no dollar floor. The licence needs two years of trade experience, the PSI exam, $500,000 general liability insurance and a Guaranty Fund assessment; salespeople need an MHIC salesperson licence.",
      "Maryland caps the deposit at one-third of the contract and forbids any payment before the written contract is signed (Md. Code, Bus. Reg. 8-617); the contract must carry the MHIC licence number — verify it at the MHIC licence lookup.",
      "What is Maryland's deposit limit for a home improvement contract?",
      "Maryland limits the deposit to no more than one-third of the home improvement contract price at or before signing, and forbids any payment before the written contract is signed (Md. Code, Bus. Reg. 8-617). The contractor must hold an MHIC licence with $500,000 in liability insurance, and the contract must show the MHIC number. On the {home} median Maryland home, the {allin} all-in sample exceeds a one-third deposit by a wide margin, so hold the rest to the payment schedule in the contract.",
      "Maryland Home Improvement Commission (MHIC)", "https://labor.maryland.gov/license/mhic/"),

    R("Massachusetts", "MA", "massachusetts", "new-england", "Boston", 6.25, 6.25, "materials",
      "Massachusetts' sales tax is 6.25% with no local add-on. Services are not taxed and separately stated labour is not taxable; the contractor pays tax on materials when buying them and includes it in the bid.",
      "HIC registration + CSL",
      "The Office of Consumer Affairs and Business Regulation registers Home Improvement Contractors (HIC) for work on existing owner-occupied 1-4 family homes (guidance applies it to jobs over $500 or more than $5,000 a year), and structural work that needs a permit also needs a Construction Supervisor Licence on the job. Registration carries a Guaranty Fund payment, and permits to work on homes built before 1978 need lead-safe practices.",
      "Massachusetts caps a home improvement deposit at the greater of one-third of the contract or the actual cost of special-order materials (M.G.L. c. 142A, s. 2), and the final payment cannot be demanded until the contract is complete to the parties' satisfaction — check the HIC registration and the CSL on permit work.",
      "How much deposit can a Massachusetts home improvement contractor ask for?",
      "At most the greater of one-third of the total contract price or the actual cost of special-order materials that must be ordered in advance (M.G.L. c. 142A, s. 2(a)(6)), and no final payment until the contract is complete to the parties' satisfaction. The contractor must be registered as a Home Improvement Contractor and, for permit work such as structural framing, roofing or windows, a Construction Supervisor Licence must be on the job. On the {home} median Massachusetts home, a {minor} minor kitchen keeps the one-third deposit well below the {allin} all-in sample.",
      "Massachusetts Office of Consumer Affairs and Business Regulation — HIC registration",
      "https://www.mass.gov/info-details/home-improvement-contractor-registration-and-renewal"),

    R("Michigan", "MI", "michigan", "east-north-central", "Detroit", 6.00, 6.00, "materials",
      "Michigan's sales tax is 6% with no local add-on. The state taxes goods, not real property repair labour; the contractor pays tax on materials and cannot add it as a separate line to the homeowner.",
      "LARA residential builder / M&A licence ($600+)",
      "Michigan's LARA licenses residential builders and maintenance & alteration (M&A) contractors for residential jobs of $600 or more (MCL 339.2403), with 60 hours of pre-licensure education and a state exam. Painting was removed from the M&A licence in 2018.",
      "Michigan's licence threshold is only $600 — check the LARA licence for the contractor and the qualifying individual, and confirm which licence class (builder versus M&A) matches the scope.",
      "Does Michigan license small remodeling jobs?",
      "Yes — Michigan's LARA licenses residential builders and maintenance & alteration (M&A) contractors for residential jobs of $600 or more (MCL 339.2403), with 60 hours of pre-licensure education and a state exam; paint-only work was removed from the M&A licence in 2018. On the {home} median Michigan home a {minor} minor kitchen is well past the threshold, so check the licence and the licensed qualifier for both the {minor} minor kitchen and the {bath} bath bid.",
      "Michigan Department of Licensing and Regulatory Affairs (LARA)", "https://www.michigan.gov/lara"),

    R("Minnesota", "MN", "minnesota", "west-north-central", "Minneapolis", 6.875, 6.875, "materials",
      "Minnesota's state sales tax is 6.875% (local rates average 1.26%, 8.14% combined). Construction and separately stated repair labour on real property are not taxable; the contractor pays tax on materials and does not add tax to the invoice.",
      "Residential remodeler licence",
      "The Minnesota Department of Labor and Industry licenses residential remodelers — contractors who contract directly with homeowners for more than one special skill (carpentry, interior finishing, roofing and so on). Single-skill specialty contractors do not need one except roofers; contractors under $15,000 a year in residential receipts can file a certificate of exemption.",
      "Minnesota's residential remodeler licence covers multi-trade jobs — check the DLI licence, keep the written contract, and remember that structural work also needs the local building permit.",
      "When does a Minnesota remodeler need a state licence?",
      "The Minnesota Department of Labor and Industry licenses residential remodelers who contract directly with homeowners for more than one special skill (carpentry, interior finishing, roofing and so on); single-skill specialty contractors need no licence except roofers, and contractors under $15,000 a year in residential receipts can file for an exemption. On the {home} median Minnesota home a {major} major kitchen is a multi-trade job, so the residential remodeler licence applies; the state sales tax is 6.875% (8.14% with local rates) on materials only.",
      "Minnesota Department of Labor and Industry — Residential Contractor Licensing",
      "https://dli.mn.gov/business/residential-contractors/residential-contractor-licensing"),

    R("Mississippi", "MS", "mississippi", "east-south-central", None, 7.00, 7.00, "materials",
      "Mississippi's state sales tax is 7% (local rates average 0.06%, 7.06% combined). General building repair on homes (carpentry, drywall, painting) is not taxed on the price, but plumbing, electrical, HVAC and landscaping pay 7% on gross income. The contractor pays 7% on materials.",
      "Residential remodeler licence ($10,000+)",
      "The Mississippi State Board of Contractors licenses residential remodelers for work on an existing home costing more than $10,000; new homes over $50,000 need a residential builder licence, and commercial work needs a certificate of responsibility at $50,000 (Miss. Code 31-3-1).",
      "Mississippi's residential remodeler licence begins at $10,000 on existing homes — verify the MSBOC licence, and note that plumbing, electrical and HVAC trades pay 7% sales tax on their gross income to you.",
      "When does a Mississippi remodeler need a state licence?",
      "The Mississippi State Board of Contractors licenses residential remodelers for work on an existing home costing more than $10,000; a residential builder licence is needed for new homes over $50,000, and commercial work needs a certificate of responsibility at $50,000. On the {home} median Mississippi home, a {minor} minor kitchen sits near the $10,000 line while a {bath} bath or {major} major kitchen crosses it — check the MSBOC licence, and remember that plumbing, electrical and HVAC pay 7% sales tax on gross income.",
      "Mississippi State Board of Contractors", "https://www.msboc.us/"),

    R("Missouri", "MO", "missouri", "west-north-central", "St. Louis", 4.225, 4.225, "materials",
      "Missouri's state sales tax is 4.225% and local rates average 4.22% (8.44% combined). Contractors repairing real property do not charge sales tax; the contractor pays use tax on materials as the consumer.",
      "No state licence (local only)",
      "Missouri has no state home improvement or general contractor licence. Kansas City, St. Louis and other cities require business licences, and some license contractors for permitted work; electrical, plumbing and HVAC are licensed by cities and counties.",
      "Missouri sets no state licensing or deposit cap — check the city or county licence and permit office where the job is, and tie payments to completed work.",
      "Does Missouri license home improvement contractors?",
      "Missouri has no state home improvement or general contractor licence; Kansas City and St. Louis require business licences and some local governments license contractors for permitted work, while electrical, plumbing and HVAC are licensed locally. On the {home} median Missouri home a {minor} minor kitchen is checked at the city level, and the state sales tax of 4.225% (8.44% with local rates) applies to materials only.",
      "Missouri Attorney General — Consumer Protection", "https://ago.mo.gov/"),

    R("Montana", "MT", "montana", "mountain", None, 0.00, 0.00, "none",
      "Montana has no general sales tax, so a remodel carries no state sales tax on materials or labour.",
      "Contractor registration (employers)",
      "Montana's Department of Labor & Industry requires construction contractor registration once a contractor has employees (application fee $70, and workers' comp for the crew). Independent contractors without employees do not need it; electrical and plumbing trades are licensed by the state.",
      "Montana has no sales tax and no state general contractor licence — its contractor registration is triggered by having employees, so ask for the registration certificate and workers' comp proof.",
      "Does Montana charge sales tax on a remodel?",
      "No — Montana has no general sales tax, so a remodel carries no state sales tax on materials or labour. Montana's Department of Labor & Industry does require construction contractor registration once a contractor has employees (a $70 application and workers' comp for the crew), and electrical and plumbing work is state-licensed. On the {home} median Montana home a {minor} minor kitchen is priced off the regional cost index of {index} with no tax line.",
      "Montana Department of Labor & Industry — Construction Contractor Registration",
      "https://erd.dli.mt.gov/work-comp-regulations/montana-contractor/construction-contractor-registration"),

    R("Nebraska", "NE", "nebraska", "west-north-central", None, 5.50, 5.50, "materials",
      "Nebraska's state sales tax is 5.5% (local rates average 1.48%, 6.98% combined). Contractor labour has not been taxable since October 2007; the contractor pays tax on materials as the consumer (depending on the contractor option chosen).",
      "State contractor registration ($40/yr)",
      "Nebraska's Contractor Registration Act requires every contractor and subcontractor doing business in the state to register with the Department of Labor ($40 a year since August 2026, no exam); workers' comp certificates must be on file when there are employees. Actual licensing of builders, plumbers and HVAC contractors is local (Omaha, Lincoln).",
      "Nebraska's state filing is a registration, not a licence — check the local city licence (Omaha or Lincoln) for the permit work and confirm the Department of Labor registration and insurance.",
      "Does Nebraska license contractors at the state level?",
      "Nebraska registers every contractor and subcontractor with its Department of Labor ($40 a year, no exam) under the Contractor Registration Act, but actual contractor licensing is local — Omaha and Lincoln license builders, plumbers and HVAC contractors, and smaller counties exempt many contractors. On the {home} median Nebraska home a {minor} minor kitchen needs the local permit and registration, and the 5.5% state sales tax (6.98% with local rates) applies to materials while labour has not been taxable since 2007.",
      "Nebraska Department of Labor — Contractor Registration", "https://dol.nebraska.gov/LaborStandards/Contractors"),

    R("Nevada", "NV", "nevada", "mountain", None, 6.85, 6.85, "materials",
      "Nevada's state sales tax is 6.85% (local rates average 1.39%, 8.24% combined). Repair labour is not taxable if it is separately stated, but a single combined charge is fully taxable; the contractor pays tax on materials as the consumer.",
      "NSCB licence from $1,000",
      "The Nevada State Contractors Board (NSCB) licenses any job of $1,000 or more in labour and materials or any job that needs a permit (typically B-2 Residential and Small Commercial, or the matching C specialty). Licensing needs exams, verified experience, a financial review and a bond set from the contractor's monetary limit; residential contractors also fall under the residential recovery fund.",
      "Nevada caps the deposit on an owner-occupied single-family home improvement at $1,000 or 10% of the contract, whichever is less (NRS 624.970, since October 2023) unless the contractor filed a $100,000 consumer bond — and an unlicensed contractor cannot sue to collect (NRS 624.320).",
      "How much deposit can a Nevada contractor ask for on a home improvement?",
      "No more than $1,000 or 10% of the aggregate contract price, whichever is less, for an improvement to an owner-occupied single-family home (NRS 624.970, effective October 1, 2023) — unless the residential contractor has filed a $100,000 consumer-protection bond with the Board. The NSCB licence starts at $1,000 of work or any permit, and an unlicensed contractor cannot sue to collect. On the {home} median Nevada home the {allin} all-in sample makes the $1,000 cap the binding limit on a deposit.",
      "Nevada State Contractors Board (NSCB)", "https://www.nvcontractorsboard.com/"),

    R("New Hampshire", "NH", "new-hampshire", "new-england", None, 0.00, 0.00, "none",
      "New Hampshire has no general sales tax, so a remodel carries no state sales tax on materials or labour.",
      "No state licence (town rules)",
      "New Hampshire has no state home improvement or general contractor licence; town and city rules vary, and the state Attorney General handles home improvement fraud complaints. Electricians, plumbers and fuel technicians are state-licensed.",
      "New Hampshire has no state contractor board or sales tax — check the town permit and licensing rules, and verify the state trade licences for electrical, plumbing and fuel work.",
      "Does New Hampshire license home remodelers?",
      "No — New Hampshire has no state home improvement or general contractor licence; town and city rules vary, and the Attorney General's office handles home improvement fraud complaints. Electricians, plumbers and fuel technicians are licensed by the state, and there is no general sales tax, so a {minor} minor kitchen on the {home} median New Hampshire home carries no state tax line.",
      "New Hampshire Department of Justice — Consumer Protection", "https://www.doj.nh.gov/consumer/"),

    R("New Jersey", "NJ", "new-jersey", "middle-atlantic", None, 6.625, 6.625, "materials",
      "New Jersey's state sales tax is 6.625% (no local add-on; Salem County collects 3.3125%). Repair and maintenance labour is taxable, but a capital improvement with Form ST-8 is exempt — the contractor pays tax on materials and includes it in the bid.",
      "HIC registration",
      "New Jersey's Division of Consumer Affairs registers Home Improvement Contractors; the registration number must appear on contracts, ads and vehicles, and the contractor must carry at least $500,000 commercial general liability insurance. Home improvement contracts over $500 must be in writing, give start and completion dates and include a three-day cancellation notice.",
      "For a remodel, get the capital-improvement exemption (Form ST-8) so the state tax applies to materials only, check the HIC registration at the Division of Consumer Affairs, and insist on the written contract with a three-day cancellation notice.",
      "What is New Jersey's HIC registration and the capital-improvement exemption?",
      "New Jersey's Division of Consumer Affairs registers Home Improvement Contractors, who must show the registration number on contracts, ads and vehicles and carry $500,000 in commercial general liability insurance; contracts over $500 must be written with start and completion dates and a three-day cancellation notice. Repair and maintenance labour is taxable, but a capital improvement backed by Form ST-8 is exempt — the contractor pays tax on materials instead. On the {home} median New Jersey home a {minor} minor kitchen is a capital improvement, so ask for the ST-8 form and the HIC number.",
      "New Jersey Division of Consumer Affairs — Home Improvement Contractor", "https://www.njconsumeraffairs.gov/hic/"),

    R("New Mexico", "NM", "new-mexico", "mountain", None, 4.875, 4.875, "full",
      "New Mexico has no sales tax; its Gross Receipts Tax (4.875% state, local rates average 2.79%, 7.67% combined) applies to construction and repair services on the contractor's gross receipts, including labour, and is customarily passed on. Materials bought with an NTTC are taxed inside the gross receipts.",
      "CID licence (GB-2)",
      "The New Mexico Regulation and Licensing Department's Construction Industries Division (CID) licenses construction work, usually the GB-2 residential licence or the matching GS specialty, with a narrow handyman exemption for minor unpermitted work.",
      "New Mexico's GRT applies to the whole contract, labour included — enter the local GRT rate rather than the state 4.875% to see the full effect, and verify the CID licence class on the CID website.",
      "Does New Mexico tax remodel labour?",
      "Yes. New Mexico levies Gross Receipts Tax on the contractor's gross receipts from construction and repair services, labour included — 4.875% at the state level plus local rates averaging 2.79% (7.67% combined), usually passed on to the homeowner. Materials bought tax-free with an NTTC are taxed inside the gross receipts. On the {home} median New Mexico home, a {minor} minor kitchen therefore carries GRT on the full contract, and the calculator applies {sales}% to the whole bid.",
      "New Mexico Regulation and Licensing Department — Construction Industries Division",
      "https://www.rld.nm.gov/construction-industries/"),

    R("New York", "NY", "new-york", "middle-atlantic", "New York", 4.00, 4.00, "materials",
      "New York's state sales tax is 4% (local rates average 4.54%, 8.54% combined). Repair, maintenance and installation work is taxable, but a capital improvement with Form ST-124 is exempt from tax on the invoice — the contractor pays tax on materials and includes it in the bid.",
      "Local licences (NYC, Long Island, Westchester)",
      "New York State does not license home improvement contractors, but General Business Law 771 requires a written contract for home improvement jobs over $500. New York City's DCWP licenses home improvement contractors for residential jobs over $200, and Nassau, Suffolk, Westchester, Rockland, Putnam and Yonkers license them locally.",
      "Ask for Form ST-124 to establish the job as a capital improvement so the state and local sales tax stays on materials only, and check the NYC DCWP or county licence for the jurisdiction where the job is.",
      "Does New York tax a home improvement contract?",
      "A capital improvement is exempt from sales tax on the invoice when the homeowner gives the contractor Form ST-124 — the contractor still pays tax on building materials and includes it in the bid. Repair, maintenance and installation work, by contrast, is taxable on the full charge. New York State licenses no contractors itself but requires a written contract for home improvement jobs over $500, and New York City (DCWP, jobs over $200) and the Long Island and Hudson Valley counties license them. On the {home} median New York home a {minor} minor kitchen qualifies as a capital improvement.",
      "NYC Department of Consumer and Worker Protection — Home Improvement Contractor licence",
      "https://www.nyc.gov/site/dca/businesses/license-checklist-home-improvement-contractor.page"),

    R("North Carolina", "NC", "north-carolina", "south-atlantic", None, 4.75, 4.75, "materials",
      "North Carolina's state sales tax is 4.75% (local rates average 2.25%, 7.00% combined). Repair, maintenance and installation services to real property are taxable, while capital improvements (Form E-589CI) are exempt from tax on the invoice — the contractor pays tax on materials.",
      "GC licence from $40,000",
      "The North Carolina Licensing Board for General Contractors issues a general contractor licence, with a residential classification for home work, for any project of $40,000 or more. Below $40,000 there is no state licence for general remodelling; electrical, plumbing and HVAC work needs its own state licence at any dollar amount.",
      "North Carolina's licence line is $40,000 — on smaller jobs check the specialty trade licences instead; ask for the contractor's Form E-589CI capital improvement certificate so the sales tax stays on materials.",
      "When does North Carolina require a general contractor licence?",
      "The North Carolina Licensing Board for General Contractors requires a general contractor licence (residential classification for homes) on any project of $40,000 or more; below that there is no state licence for general remodelling, though electrical, plumbing and HVAC work needs its own state licence at any amount. On the {home} median North Carolina home, a {major} major kitchen can cross the $40,000 line while a {minor} minor kitchen stays under it, and repair or installation labour is taxable unless the job is filed as a capital improvement (Form E-589CI).",
      "North Carolina Licensing Board for General Contractors", "https://www.nclbgc.org/"),

    R("North Dakota", "ND", "north-dakota", "west-north-central", None, 5.00, 5.00, "materials",
      "North Dakota's state sales tax is 5% (local rates average 2.09%, 7.09% combined). Repair labour is not taxable; the contractor pays tax on materials as the consumer and does not itemise it as sales tax on the bill.",
      "Contractor licence over $4,000",
      "The North Dakota Secretary of State licenses contractors for any job over $4,000, classed A through D by the size of job the contractor can take (from $100 for Class D to $450 for Class A), renewing by March 1 each year.",
      "North Dakota's licence kicks in at $4,000 of contract value and is classed by job size — check that the contractor's class covers your project, and that the written contract matches the class limit.",
      "When does a North Dakota contractor need a state licence?",
      "The North Dakota Secretary of State licenses contractors for any job over $4,000, classed A through D by the size of job the contractor can take — from Class D ($100, small jobs) up to Class A ($450), renewing by March 1 each year. On the {home} median North Dakota home a {minor} minor kitchen sits above the $4,000 line, so ask for the licence and confirm the class covers the contract value.",
      "North Dakota Secretary of State — Contractor Licensing", "https://www.sos.nd.gov/"),

    R("Ohio", "OH", "ohio", "east-north-central", "Columbus", 5.75, 5.75, "materials",
      "Ohio's state sales tax is 5.75% (local rates average 1.54%, 7.29% combined). Repair of real property is not a taxable service (repairing appliances is); the contractor pays tax on materials as the consumer.",
      "No state GC licence (city registration)",
      "Ohio's state contractor licences cover commercial electrical, HVAC, plumbing and refrigeration only. Many Ohio cities require contractor registration for permit work; check the city where the job is.",
      "Ohio licenses no general contractors at state level — register with the city building department that issues the permit, and verify the state trade licences for electrical, plumbing and HVAC.",
      "Does Ohio license home improvement contractors?",
      "Not at the state level — Ohio's state contractor licences cover commercial electrical, HVAC, plumbing, hydronics and refrigeration only. Many cities such as Columbus, Cleveland and Cincinnati require contractor registration for permit work, so check the city where the job is. On the {home} median Ohio home a {minor} minor kitchen is checked locally, and the 5.75% state sales tax (7.29% with local rates) applies to materials only.",
      "Ohio Department of Commerce", "https://com.ohio.gov/"),

    R("Oklahoma", "OK", "oklahoma", "west-south-central", None, 4.50, 4.50, "materials",
      "Oklahoma's state sales tax is 4.5% and local rates average 4.56% (9.06% combined). Real property repair labour is not a listed taxable service; contractors pay sales tax on materials as the consumer.",
      "Roofers registered (no GC licence)",
      "Oklahoma has no state home improvement or general contractor licence; the statewide contractor registration run by the Oklahoma Construction Industries Board covers roofers only. Electrical, plumbing and mechanical work is licensed by the CIB.",
      "Oklahoma's only statewide contractor registration is for roofers — ask for the roofing registration on roof work, verify the CIB trade licences, and check the city permit office.",
      "Does Oklahoma require a roofing contractor to register?",
      "Yes — Oklahoma's statewide contractor registration run by the Construction Industries Board covers roofers only, while electrical, plumbing and mechanical work is licensed by the CIB. Oklahoma has no state general contractor or home improvement licence, so other trades are checked at the city or county level. On the {home} median Oklahoma home a {minor} minor kitchen is checked locally, and the state sales tax is 4.5% (9.06% with local rates) on materials only.",
      "Oklahoma Construction Industries Board", "https://www.ok.gov/cib/"),

    R("Oregon", "OR", "oregon", "pacific", None, 0.00, 0.00, "none",
      "Oregon has no state sales tax, so a remodel carries no state sales tax on materials or labour.",
      "CCB licence (any paid job)",
      "The Oregon Construction Contractors Board (CCB) licenses any paid home improvement work, with a residential endorsement: 16 hours of pre-licence training, an 80-question exam, a $400 two-year licence (since July 2025) and a $25,000 bond for residential general contractors ($20,000 specialty). Only casual work under $1,000 is exempt.",
      "Oregon's CCB licence covers almost every paid job — verify the CCB number and the bond, and know that an unlicensed contractor cannot sue to collect (ORS 701.131).",
      "Does Oregon require a CCB licence for a small remodel?",
      "Yes — the Oregon Construction Contractors Board licenses any paid home improvement work with a residential endorsement (16 hours of pre-licence training, an 80-question exam, a $400 two-year licence and a $25,000 residential general contractor bond); only casual, minor work under $1,000 is exempt, and an unlicensed contractor cannot sue to collect (ORS 701.131). On the {home} median Oregon home a {minor} minor kitchen is firmly inside the CCB system, and Oregon has no sales tax on the work.",
      "Oregon Construction Contractors Board (CCB)", "https://www.oregon.gov/ccb/"),

    R("Pennsylvania", "PA", "pennsylvania", "middle-atlantic", "Philadelphia", 6.00, 6.00, "materials",
      "Pennsylvania's state sales tax is 6% (Allegheny 7%, Philadelphia 8% with local add-ons). Repairing real estate is a construction activity and is not taxed on the invoice; the contractor pays tax on materials when buying them.",
      "HICPA registration",
      "Pennsylvania's Home Improvement Consumer Protection Act (HICPA) requires home improvement contractors who do $5,000 or more of home improvement work a year to register with the Attorney General's office ($100 for two years, $50,000 bodily injury and $50,000 property damage cover). Contracts must be written and signed with a three-day right to cancel.",
      "Pennsylvania caps deposits on contracts over $5,000 at one-third of the price plus special-order materials, and requires the three-day cancellation notice — verify the HICPA registration number with the Attorney General before signing.",
      "What is Pennsylvania's HICPA registration and deposit rule?",
      "The Home Improvement Consumer Protection Act requires contractors who do $5,000 or more of home improvement work a year to register with the Pennsylvania Attorney General ($100 for two years, $50,000 bodily injury and $50,000 property damage insurance), and every contract must be written, signed and carry a three-day right to cancel. Deposits on contracts over $5,000 are capped at one-third of the price plus the cost of special-order materials. On the {home} median Pennsylvania home a {minor} minor kitchen is inside HICPA; check the registration number before you pay.",
      "Pennsylvania Office of Attorney General — Home Improvement", "https://www.attorneygeneral.gov/"),

    R("Rhode Island", "RI", "rhode-island", "new-england", None, 7.00, 7.00, "materials",
      "Rhode Island's sales tax is 7% with no local add-on. The contractor is taxed on materials, not on labour; the contractor pays the tax and includes it in the bid.",
      "CRLB registration",
      "The Rhode Island Contractors' Registration and Licensing Board (CRLB) requires contractor registration, with a 5-hour pre-registration course, $500,000 liability insurance, workers' comp for employees, a $150 fee and continuing education at renewal. From January 1, 2028, builders of new homes and structural remodelers will need a licence on top of registration.",
      "Rhode Island's registration covers non-structural work today; verify the CRLB registration and the $500,000 insurance certificate, and note that structural remodelling needs a licence from 2028.",
      "Does Rhode Island require contractors to register?",
      "Yes — the Rhode Island Contractors' Registration and Licensing Board requires registration, with a 5-hour pre-registration course, $500,000 in liability insurance, workers' comp for employees and a $150 fee, renewed with continuing education. From January 1, 2028, new-home builders and structural remodelers will also need a licence. On the {home} median Rhode Island home a {minor} minor kitchen is non-structural and stays registration-only, with the 7% state sales tax applying to materials.",
      "Rhode Island Contractors' Registration and Licensing Board (CRLB)", "https://crb.ri.gov/"),

    R("South Carolina", "SC", "south-carolina", "south-atlantic", None, 6.00, 6.00, "materials",
      "South Carolina's state sales tax is 6% (local rates average 1.49%, 7.49% combined). The contractor is taxed as the consumer of materials and labour is not a taxable sale; the tax sits inside the bid.",
      "Residential builder licence",
      "The South Carolina Residential Builders Commission (Department of Labor, Licensing and Regulation) licenses residential builders — with a $15,000 bond — for general residential construction and remodelling. Single-trade remodellers register as residential specialty contractors and need a bond once a job tops $5,000; commercial work needs a licence over $10,000.",
      "Check the LLR licence or specialty registration with its bond before signing; South Carolina has no statutory deposit cap, so keep payments tied to completed work.",
      "Does South Carolina require a licence for a home remodel?",
      "South Carolina's Residential Builders Commission at LLR licenses residential builders (with a $15,000 bond) for general residential construction and remodelling; single-trade remodellers register as residential specialty contractors and post a bond once a job exceeds $5,000, while commercial work needs a licence over $10,000. On the {home} median South Carolina home a {minor} minor kitchen needs the licence or specialty registration on file, and the state sales tax is 6% (7.49% with local rates) on materials only.",
      "South Carolina Department of Labor, Licensing and Regulation (LLR)", "https://llr.sc.gov/"),

    R("South Dakota", "SD", "south-dakota", "west-north-central", None, 4.20, 2.00, "full",
      "South Dakota's state sales tax is 4.2% (local rates average 1.91%, 6.11% combined), and repair and remodelling of real property also pays a 2% contractor's excise tax on the contractor's gross receipts, usually passed on. The contractor pays sales tax on materials too.",
      "No state licence (excise tax licence)",
      "South Dakota has no state home improvement or general contractor licence; electricians and plumbers are licensed by the state, and cities such as Sioux Falls and Rapid City set their own rules. A contractor's excise tax licence is needed for real property work.",
      "South Dakota adds a 2% contractor's excise tax on the gross contract price on top of the 4.2% sales tax on materials — the calculator applies the 2% excise rate to the full contract; check city rules in Sioux Falls and Rapid City.",
      "What is South Dakota's contractor's excise tax?",
      "South Dakota charges a 2% contractor's excise tax on the gross receipts of anyone doing real property repair or remodelling (including labour), usually passed on to the homeowner, on top of the 4.2% state sales tax (local rates bring it to 6.11%) the contractor pays on materials. The state licenses no general contractors; electricians and plumbers are state-licensed and cities such as Sioux Falls and Rapid City set their own rules. On the {home} median South Dakota home a {minor} minor kitchen carries the 2% excise tax on the full contract.",
      "South Dakota Department of Revenue", "https://dor.sd.gov/"),

    R("Tennessee", "TN", "tennessee", "east-south-central", "Nashville", 7.00, 7.00, "materials",
      "Tennessee's state sales tax is 7% (local rates average 2.61%, 9.61% combined). Work on real property is not taxed to the homeowner (repairing personal property is); the contractor pays tax on materials as the user.",
      "Licence $25,000+ · 9-county HI $3,000+",
      "The Tennessee Board for Licensing Contractors requires a contractor licence for projects of $25,000 or more statewide. In nine counties — including Davidson (Nashville), Shelby (Memphis), Knox, Hamilton and Rutherford — a state home improvement licence is also required for residential jobs of $3,000 to $25,000.",
      "Tennessee's two thresholds matter: $25,000 statewide, and $3,000 to $25,000 in nine counties including Nashville, Memphis and Knoxville — check which county the job is in and the matching licence.",
      "When does a Tennessee remodel need a licence?",
      "Tennessee's Board for Licensing Contractors requires a contractor licence for projects of $25,000 or more statewide, and in nine counties — including Davidson (Nashville), Shelby (Memphis), Knox, Hamilton and Rutherford — a state home improvement licence is required for residential jobs of $3,000 to $25,000. On the {home} median Tennessee home a {minor} minor kitchen in Nashville needs the home improvement licence, while the same job in a non-listed county falls outside the state rule; the state sales tax is 7% (9.61% with local rates) on materials.",
      "Tennessee Department of Commerce & Insurance — Board for Licensing Contractors",
      "https://www.tn.gov/commerce/regboards/contractors.html"),

    R("Texas", "TX", "texas", "west-south-central", "Dallas", 6.25, 6.25, "materials",
      "Texas' state sales tax is 6.25% (local rates average 1.95%, 8.20% combined). Residential repair and remodelling labour is not taxable; the contractor pays tax on materials in a lump-sum contract. Non-residential repair is taxed on the total charge.",
      "No state GC licence (TDLR trades)",
      "Texas licenses no home improvement or general contractors — the Texas Residential Construction Commission was abolished in 2009. Electrical, plumbing and HVAC work is licensed by the state (TDLR), and a few cities register contractors for permitted work.",
      "Texas has no state contractor licence to check — verify the TDLR trade licences for electrical, plumbing and HVAC, the city permit, and the contractor's insurance; Texas lets private employers opt out of workers' comp, so ask for a certificate.",
      "Does Texas require a licence for home remodelling?",
      "No — Texas licenses no home improvement or general contractors; the state agency that once registered builders and remodelers was abolished in 2009. Electrical, plumbing and HVAC work is licensed by the state through TDLR, and a few cities register contractors for permitted work. On the {home} median Texas home a {minor} minor kitchen therefore has no state licence to check, so rely on trade licences, the city permit and insurance; the state sales tax is 6.25% (8.20% with local rates) on materials, while residential remodelling labour is not taxable.",
      "Texas Department of Licensing and Regulation (TDLR)", "https://www.tdlr.texas.gov/"),

    R("Utah", "UT", "utah", "mountain", None, 6.10, 6.10, "materials",
      "Utah's state sales tax is 6.1% (including a 1.25% mandatory local add-on; local rates average 1.32% more, 7.42% combined). Labour to repair or improve real property is exempt; the contractor pays tax on materials.",
      "DOPL licence from $7,000",
      "The Utah Division of Professional Licensing (DOPL) licenses contractors from just under $7,000 in labour and materials (the handyman exemption was raised from $3,000 by HB 483 in 2024); jobs over $3,000 require an affirmation that the contractor carries liability insurance and workers' comp. Remodelers usually hold the R100 Residential and Small Commercial or B100 General Building licence, or the matching specialty.",
      "Utah's handyman line is now just under $7,000 — for real remodels check the DOPL licence and the insurance affirmation, and note that jobs over $3,000 already require the affirmation.",
      "When does a Utah remodeler need a state licence?",
      "The Utah Division of Professional Licensing licenses contractors for any job just under $7,000 in labour and materials (HB 483 in 2024 raised the handyman line from $3,000), and jobs over $3,000 already require a one-time affirmation that the contractor carries liability insurance and workers' comp. Remodelers usually hold the R100 Residential and Small Commercial or B100 General Building licence. On the {home} median Utah home a {minor} minor kitchen is above the line, so check the DOPL licence before signing.",
      "Utah Division of Professional Licensing (DOPL)", "https://dopl.utah.gov/"),

    R("Vermont", "VT", "vermont", "new-england", None, 6.00, 6.00, "materials",
      "Vermont's state sales tax is 6% (local rates average 0.39%, 6.39% combined). The contractor pays 6% on materials and does not charge the customer sales tax on the service charge.",
      "Residential contractor registration ($10,000+)",
      "The Vermont Office of Professional Regulation requires residential contractor registration for residential contracts of $10,000 or more in labour and materials, plus a written contract for those jobs, with $1,000,000 per occurrence and $2,000,000 aggregate insurance.",
      "Vermont's registration begins at $10,000 — check the OPR registration, the written contract and the $1M/$2M insurance certificate, and remember that plumbing and electrical work is licensed separately.",
      "Does Vermont require a contractor to register for a remodel?",
      "Yes, for contracts of $10,000 or more in labour and materials — the Vermont Office of Professional Regulation requires residential contractor registration and a written contract for those jobs, with $1,000,000 per occurrence and $2,000,000 aggregate liability insurance. Plumbing and electrical work is licensed separately. On the {home} median Vermont home a {minor} minor kitchen is above the $10,000 line, so ask for the OPR registration number and the insurance certificate.",
      "Vermont Office of Professional Regulation — Residential Contractors", "https://sos.vermont.gov/residential-contractors/"),

    R("Virginia", "VA", "virginia", "south-atlantic", None, 5.30, 5.30, "materials",
      "Virginia's state sales tax is 5.3% (including a 1% mandatory local add-on; local rates average 0.47% more, 5.77% combined). Services are generally not taxed and contractors are taxed as consumers of materials.",
      "DPOR licence over $1,000",
      "The Virginia Department of Professional and Occupational Regulation (DPOR) Board for Contractors licenses any job over $1,000; remodelers typically carry the Home Improvement Contractor (HIC) specialty with its own exam. Class C covers single jobs under $30,000, Class B up to $150,000 and Class A anything larger.",
      "Virginia's licence line is $1,000 — check the DPOR licence class (C, B or A) covers the contract value and that the HIC specialty is on the licence.",
      "What licence does a Virginia remodeling contractor need?",
      "The Virginia Department of Professional and Occupational Regulation licenses contractors for any job over $1,000; remodelers typically carry the Home Improvement Contractor (HIC) specialty with its own exam, and the class (C under $30,000 per job, B up to $150,000, A larger) must cover the contract value. On the {home} median Virginia home a {minor} minor kitchen fits a Class C licence and a {major} major kitchen may need a Class B — check the class on the DPOR site, with the 5.3% state sales tax (5.77% with local) on materials.",
      "Virginia Department of Professional and Occupational Regulation (DPOR)", "https://www.dpor.virginia.gov/"),

    R("Washington", "WA", "washington", "pacific", "Seattle", 6.50, 6.50, "full",
      "Washington's state sales tax is 6.5% (local rates average 3.01%, 9.51% combined), and repairing or improving a building for a consumer is a retail sale: the contractor collects retail sales tax on the full contract price, labour included, and buys incorporated materials tax-free with a reseller permit (WAC 458-20-170).",
      "L&I contractor registration",
      "The Washington Department of Labor & Industries registers contractors as general (remodelers) or specialty (single trades) contractors with no exam: a $30,000 general or $15,000 specialty bond (doubled on July 1, 2024) and $200,000 public liability plus $50,000 property damage cover, or a $250,000 combined single limit. An unregistered contractor cannot sue to collect (RCW 18.27.080).",
      "Washington taxes the full remodel contract at 6.5% plus local rates (9.51% average) — budget sales tax on the whole bid, and verify the L&I registration and bond because an unregistered contractor cannot sue to collect.",
      "Does Washington charge sales tax on remodel labour?",
      "Yes. In Washington, repairing or improving a building for a consumer is a retail sale, so the contractor collects retail sales tax on the full contract price — labour included — at 6.5% state plus local rates (9.51% average), while buying incorporated materials tax-free with a reseller permit. The contractor must register with L&I ($30,000 general bond) and carry $200,000 public liability. On the {home} median Washington home a {minor} minor kitchen therefore carries sales tax on the whole contract around the {minor} cost, and the calculator applies {sales}% to the full bid.",
      "Washington State Department of Labor & Industries — Contractor Registration",
      "https://lni.wa.gov/licensing-permits/contractors/"),

    R("West Virginia", "WV", "west-virginia", "south-atlantic", None, 6.00, 6.00, "materials",
      "West Virginia's state sales tax is 6% (local rates average 0.59%, 6.59% combined). Repair and non-capital improvements are taxed on labour and materials, but capital improvements are not taxed on the invoice — the contractor pays tax on materials.",
      "Contractor licence ($5,000 residential)",
      "The West Virginia Contractor Licensing Board licenses residential contractors for jobs of $5,000 or more and commercial contractors for $25,000 or more (W. Va. Code 30-42); painting and landscaping services are excluded.",
      "West Virginia's licence starts at $5,000 on a home — check the Contractor Licensing Board number, and make sure the contract is written as a capital improvement so labour is not taxed.",
      "When does a West Virginia remodel need a contractor licence?",
      "The West Virginia Contractor Licensing Board licenses residential contractors for jobs of $5,000 or more (commercial from $25,000), with painting and landscaping excluded under W. Va. Code 30-42. Repair and non-capital improvements are taxed on labour and materials, while a capital improvement is not taxed on the invoice and the contractor pays tax on materials. On the {home} median West Virginia home a {minor} minor kitchen is above the $5,000 line, so check the licence and the capital-improvement language in the contract.",
      "West Virginia Contractor Licensing Board (W. Va. Code 30-42)", "https://code.wvlegislature.gov/30-42-3/"),

    R("Wisconsin", "WI", "wisconsin", "east-north-central", "Milwaukee", 5.00, 5.00, "materials",
      "Wisconsin's state sales tax is 5% (local rates average 0.72%, 5.72% combined). Real property repair is not taxable (furnaces, AC units and water heaters are), and landscaping and lawn care are taxed; the contractor pays tax on materials as the consumer.",
      "Dwelling Contractor credential (permits)",
      "Wisconsin has no general home improvement licence. Contractors who pull building permits for one- and two-family homes need a Dwelling Contractor credential and a certified qualifier (with continuing education) from the Department of Safety and Professional Services; ATCP 110 sets contract and disclosure rules for residential work.",
      "Wisconsin's Dwelling Contractor credential is tied to pulling permits on 1-2 family homes — check it with DSPS, and make sure the contract follows the ATCP 110 disclosure rules.",
      "Does Wisconsin license home remodelers?",
      "Wisconsin has no general home improvement licence, but contractors who pull building permits for one- and two-family homes need a Dwelling Contractor credential and a certified qualifier from the Department of Safety and Professional Services, and ATCP 110 sets contract and disclosure rules for residential work. On the {home} median Wisconsin home a {minor} minor kitchen needs the permit and the credential, and the state sales tax is 5% (5.72% with local rates) on materials.",
      "Wisconsin Department of Safety and Professional Services (DSPS)", "https://dsps.wi.gov/"),

    R("Wyoming", "WY", "wyoming", "mountain", None, 4.00, 4.00, "materials",
      "Wyoming's state sales tax is 4% (local rates average 1.56%, 5.56% combined). Labour to real property is not taxable; the contractor pays tax on materials as the consumer.",
      "No state licence (electrical only)",
      "Wyoming has no state contractor board for general or home improvement work; only electrical is licensed by the state (Department of Fire Prevention & Electrical Safety), and cities and counties license other trades locally (Cheyenne, Casper). Most contractors register their business with the Secretary of State.",
      "Wyoming sets no state general contractor licence or deposit cap — check the city or county licence where the job is, verify the state electrical licence on electrical work, and tie payments to completed work.",
      "Does Wyoming license home remodelers?",
      "No — Wyoming has no state contractor board for general or home improvement work; only electrical contractors are licensed by the state through the Department of Fire Prevention & Electrical Safety, and cities and counties such as Cheyenne and Casper license other trades locally. Most contractors register their business with the Secretary of State. On the {home} median Wyoming home a {minor} minor kitchen is checked at the city level, and the 4% state sales tax (5.56% with local rates) applies to materials only.",
      "Wyoming Secretary of State — Business Registration", "https://sos.wyo.gov/"),
]

BY_ABBR = {s["abbr"]: s for s in STATES}
