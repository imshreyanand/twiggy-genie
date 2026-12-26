"""Common Hindi and Hinglish phrases with deterministic handling of hard constraints."""

import re


def is_hinglish(text: str) -> bool:
    return bool(
        re.search(
            r"[\u0900-\u097f]|\b(?:mujhe|dikhao|chahiye|chahie|bina|andar|kam|teekha|tikha|zyada|kuch|accha|batao|karo|kar do|dikhaao|mangao|haan|nahi|bhook|mein|chalo|dena|lagao|kaise|wala|waala|khana)\b",
            text,
            re.I,
        )
    )


def normalize(text: str) -> str:
    # Keep the original utterance for Gemini. Parse these phrases independently
    # so a partial model response cannot silently lose a hard restriction.
    low = text.casefold().translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    low = re.sub(
        r"\b(?:kam|thoda kam)\s+(?:teekha|teekhi|tikha|tikhi|spicy)\b",
        "less spicy",
        low,
    )
    low = re.sub(r"\b(?:dikhao|dikhaao|batao)\b", "show", low)
    low = re.sub(r"\b(?:shakahari|shakahaari)\b", "vegetarian", low)
    low = re.sub(r"\b(?:kuch|khana|khaana)\b", "food", low)
    low = re.sub(r"\b(?:ek|एक)\s+(?=paneer|dosa|masala|pizza|biryani|idli)", "1 ", low)
    low = re.sub(r"\b(?:ke andar|ke under|se neeche)\b", "ke andar", low)
    low = re.sub(
        r"\b(?:do sau|teen sau|chaar sau|paanch sau)\b",
        lambda m: str(
            {"do": 200, "teen": 300, "chaar": 400, "paanch": 500}[m.group().split()[0]]
        ),
        low,
    )
    for src, dst in (
        ("रुपये", "rupees"),
        ("रुपए", "rupees"),
        ("से कम", "se kam"),
        ("के अंदर", "ke andar"),
        ("के अन्दर", "ke andar"),
        ("मिनट", "minutes"),
        ("शाकाहारी", "vegetarian"),
        ("के बिना", "ke bina"),
        ("बिना", "bina"),
        ("मूंगफली", "peanut"),
        ("मसालेदार", "spicy"),
        ("दिखाओ", "show"),
        ("पनीर", "paneer"),
        ("डोसा", "dosa"),
        ("बिरयानी", "biryani"),
        ("कम तीखा", "less spicy"),
        ("तीखा", "spicy"),
        ("में", "mein"),
        ("मसाला", "masala"),
        ("दूध", "dairy"),
    ):
        low = low.replace(src, dst)
    low = re.sub(r"\b(?:moongphali|mungfali|moongfali)\b", "peanut", low)
    low = re.sub(r"\b(?:doodh|dudh)\b", "dairy", low)
    low = re.sub(
        r"\b(peanuts?|dairy|milk|gluten|eggs?|soy|shellfish|tree nuts?)\s+(?:ke bina|mat dalna|nahi|nahi chahiye)\b",
        r"without \1",
        low,
    )
    low = re.sub(r"\bbina\b", "without", low)
    low = re.sub(r"\b(?:kam|zyada nahi)\s+(?:teekha|tikha|spicy)\b", "less spicy", low)
    low = re.sub(r"\b(?:teekha|tikha|chatpata)\b", "spicy", low)
    low = re.sub(
        r"\b(\d+)\s*(?:minute|minutes|min|mins)\s*(?:ke andar|mein|me)\b",
        r"within \1 minutes",
        low,
    )
    low = re.sub(
        r"(?:₹\s*|rs\.?\s*)?(\d[\d,]*)\s*(?:rupees?|rupaye|rs\.?)?\s*(?:ke andar|ke under|se kam|tak|mein|me)\b",
        r"under ₹\1",
        low,
    )
    low = re.sub(r"\b(?:do|दो)\s+(?=paneer|dosa|masala|pizza|biryani|idli)", "2 ", low)
    low = re.sub(r"\b(\d+)\s*(?:kar do|kardo|कर दो)\b", r"make it \1", low)
    return re.sub(
        r"\b(?:do kar do|do kardo|दो कर दो|quantity do karo)\b", "make it 2", low
    )


def local_reply(reply: str) -> str:
    # Preserve names and authoritative commerce values; fall back to the original
    # on errors and custom responses rather than inventing a translated total.
    return (
        reply.replace("Your order is placed with ", "Order place ho gaya: ")
        .replace("You can track it here.", "Yahaan track karein.")
        .replace("Your cart total is ₹", "Cart ka total hai ₹")
        .replace(
            "This order is above ₹2,000, so I will ask you to confirm again.",
            "₹2,000 se zyada hai, isliye dobara confirmation chahiye.",
        )
        .replace(
            "I couldn't find that request within your dietary, allergy, budget or delivery constraints.",
            "Aapki saari sharton ke hisaab se yeh dish nahi mili.",
        )
        .replace(
            "Would you like to try a different dish or cuisine?",
            "Koi aur dish ya cuisine try karein?",
        )
        .replace(
            "What kind of food are you in the mood for?", "Aaj kya khane ka mann hai?"
        )
        .replace("Your cart is updated. Total:", "Cart update ho gaya. Total:")
        .replace(
            "Here are suitable options from the live menu: ",
            "Menu se ye options mile: ",
        )
        .replace("Which would you like?", "Aapko kaunsa pasand hai?")
        .replace(
            "What cuisine or kind of meal are you in the mood for?",
            "Aaj kya khane ka mann hai?",
        )
        .replace("Your cart is empty.", "Aapka cart khaali hai.")
        .replace("Please review your order from ", "Apna order check karein: ")
        .replace("The total is ₹", "Total hai ₹")
        .replace("and estimated delivery is ", "aur delivery ka estimate hai ")
        .replace("Shall I place it?", "Order place kar doon?")
        .replace("Your total is ₹", "Aapka total hai ₹")
        .replace(
            "Please confirm once more that you want to place this order.",
            "Order place karne ke liye ek baar aur confirm karein.",
        )
        .replace(
            "Review cancelled. Your cart is still available.",
            "Review cancel ho gaya. Aapka cart abhi bhi hai.",
        )
        .replace(
            "Here are compatible alternatives to consider.",
            "Ye doosre options dekh sakte hain.",
        )
        .replace(
            "Please review your cart before confirming an order.",
            "Confirm karne se pehle cart check karein.",
        )
    )
