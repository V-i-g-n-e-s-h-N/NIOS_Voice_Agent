"""File paths for Home Science, need to add more later"""

NIOS = "https://nios.ac.in/media/documents/"
HOME_SCIENCE = NIOS + "SecHmscicour/"

# One archive holds every Class 10 subject, so these work for new subjects too
CLASS_10_PAPERS = {
    "2026-04": NIOS + "qpSec_Sr-Sec-April-2026/Sec_April26.rar",
    "2025-10": NIOS + "qpSec_Sr-Sec-Oct-2025/Sec_Oct25.rar",
    "2025-04": NIOS + "qpSec_Sr-Sec-April-2025/Sec_April25.rar",
    "2024-10": NIOS + "qpSec_Sr-Sec-Oct-2024/Sec_Oct24.rar",
    "2024-04": NIOS + "qpSec_Sr-Sec-april-2024/QP_SecApril2024.rar",
}

HOME_SCIENCE_LESSONS = [
    "What is Home Science", "Food and its Nutrients", "Food Groups", "Methods of Cooking Food", "Preservation of Food",
    "Environment", "Health", "Communicable and Lifestyle Diseases", "Care and Maintenance of Fabrics", "Fibre to Fabric",
    "Fabric Finishes", "Housing", "Safety in the Home", "Introduction to Resources", "Management of Time and Energy",
    "Managing Family Income", "Life Begins", "Concept of Development", "My Family and I",
    "Adolescence: Charms and Challenges", "Ethics in Daily Life", "Consumer Beware! Be Aware!",
]

HOME_SCIENCE_WORKSHEETS = (
    [f"216_HM_Worksheet{lesson}.pdf" for lesson in range(1, 4)]
    + [f"WS_{lesson}.pdf" for lesson in range(4, 7)]
    + [f"WS_HS_216_E_L{lesson}.pdf" for lesson in range(7, 23)]
)

SUBJECTS = {
    "216": {
        "name": "Home Science",
        "class": 10,
        "lessons": HOME_SCIENCE_LESSONS,
        "textbook": {
            lesson: f"{HOME_SCIENCE}english/Home%20Science%20(Eng)%20Ch-{lesson}.pdf" for lesson in range(1, 23)
        } | {17: NIOS + "epub/216_ClassX_Home-Science_English_Part2.zip"},  #lesson 17 is only pictures
        "worksheets": {
            lesson: f"{HOME_SCIENCE}Home_Science_worksheet_216/{name}" for lesson, name in enumerate(HOME_SCIENCE_WORKSHEETS, 1)
        },
        "sample_paper": NIOS + "Course_Bifurcation_2023/SQP-MS/10th/216.pdf",
        "papers": CLASS_10_PAPERS,
    },
}
