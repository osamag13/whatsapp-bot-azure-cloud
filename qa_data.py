QA_DATA = {
    "fees": "Hamari fees structure yeh hai:\n- Admission Fee: Rs. 5000\n- Monthly Fee: Rs. 3000",
    "timing": "Office/Class timing: Subha 9:00 AM se Sham 5:00 PM (Monday-Saturday)",
    "location": "Hamara address: [Yahan apna address likhein]\nGoogle Maps: [link]",
    "admission": "Admission ke liye required documents:\n1. CNIC/B-Form copy\n2. 2 Passport size pics\n3. Previous result card",
    "contact": "Aap hum se is number par raabta kar sakte hain: 03XX-XXXXXXX",
}

DEFAULT_REPLY = (
    "Assalam o Alaikum! Aapka message mil gaya hai.\n"
    "Filhal mujhe iska fixed jawab nahi pata. Jald hi team member "
    "aapko response dega.\n\n"
    "Aap in keywords ke bare mein pooch sakte hain: fees, timing, "
    "location, admission, contact"
)

WELCOME_MESSAGE = (
    "Assalam o Alaikum! Khush aamdeed.\n"
    "Main automated assistant hoon. Neeche diye gaye keywords type karein "
    "jawab paane ke liye: fees, timing, location, admission, contact"
)


def get_reply(message: str) -> str:
    message_lower = message.lower().strip()
    for keyword, answer in QA_DATA.items():
        if keyword.lower() in message_lower:
            return answer
    return DEFAULT_REPLY
