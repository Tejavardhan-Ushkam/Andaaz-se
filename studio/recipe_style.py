"""Presentation-only cookbook phrasing. Preserve all underlying evidence and avoid inventing quantities."""
import copy
import re

_NUMBER_WORDS={"one":"1","two":"2","three":"3","four":"4","five":"5"}
_TECHNICAL=re.compile(r"\s*\((?:check spoken amount|spoken amount|as heard; please confirm|spoken addition; total not verified|observed addition; total not verified|demonstrated amount; total not verified|spoken guidance|spoon size unknown)\)",re.I)

def _capitalize(text):
    return text[:1].upper()+text[1:]

def natural_text(value):
    if not isinstance(value,str): return value
    text=_TECHNICAL.sub("",value.strip())
    text=re.sub(r"\bapproximately\b","about",text,flags=re.I)
    text=re.sub(r"\bhalf of the spoon shown\b","half a spoonful",text,flags=re.I)
    text=re.sub(r"\babout a small pinch\b","a small pinch",text,flags=re.I)
    # A teaspoonful is a teaspoon, not a conversion. Keep uncalibrated spoons as spoonfuls.
    text=re.sub(r"\bteaspoonful(s?)\b",r"teaspoon\1",text,flags=re.I)
    text=re.sub(r"\btablespoonful(s?)\b",r"tablespoon\1",text,flags=re.I)
    text=re.sub(r"\b(one|two|three|four|five)\s+(?=(?:level |heaped )?(?:teaspoon|tablespoon|spoonful|cup|gram|milliliter|ml)\b|(?:level |heaped )?(?:teaspoons|tablespoons|spoonfuls|cups|grams|milliliters)\b)",
                lambda m:_NUMBER_WORDS[m.group(1).lower()]+" ",text,flags=re.I)
    text=re.sub(r"\bAdjust the chili(?: powder)? to your preferred spiciness\.","Adjust to taste.",text,flags=re.I)
    return re.sub(r"\s+"," ",text).strip()

def instruction_text(value):
    text=natural_text(value) or ""
    text=re.sub(r"^Spoken guidance:\s*","",text,flags=re.I)
    # Assertive recipe grammar without changing optionality or negation.
    text=re.sub(r"^(?:now,?\s+)?(?:we will|we are going to|we need to|you need to)\s+(?=(?:add|mix|knead|heat|fry|cook|turn|remove|serve|check|prepare|pour|stir|lower|reduce|increase|let)\b)","",text,flags=re.I)
    text=re.sub(r"\bMix the mixture\b","Mix well",text)
    text=re.sub(r"\bthe visible material\b","the ingredients shown",text)
    text=re.sub(r"\bthe visible ingredient\b","the ingredient shown",text)
    text=re.sub(r"\bTransfer (.+?) for serving\.","Serve "+r"\1.",text)
    # Keep video guidance out of the cooking instruction unless the ingredient is unknown.
    if re.match(r"^Add (?!the ingredient\b)",text,re.I):
        text=re.sub(r"\s+using the spoon shown(?=[.!?]|$)","",text,flags=re.I)
    text=_capitalize(text)
    if text and text[-1] not in ".!?": text+="."
    return text

_CUES={
    "Liquid is visibly bubbling.":"The liquid is bubbling.",
    "The surface appears golden brown.":"Look for a golden-brown surface.",
    "The mixture appears pale.":"The mixture has a pale color.",
    "The dough surface appears smooth.":"The dough looks smooth.",
    "The dough surface appears uneven.":"Notice the uneven texture of the dough.",
    "The food pieces are touching each other.":"The pieces are touching.",
    "The food pieces are visibly separated.":"The pieces are separated.",
    "The mixture appears thick.":"The mixture looks thick.",
    "The mixture appears loose.":"The mixture looks loose.",
    "Steam is visible.":"The food is steaming.",
    "A flame is visible.":"You can see the flame.",
    "A darker surface is visible.":"The surface looks darker.",
    "Material appears to be poured using a spoon; its fill level is unclear.":"The cook adds the ingredient with a spoon.",
    "A spoon transfer is visible, but the amount is unclear.":"The cook adds the ingredient with a spoon.",
    "Material appears held between fingertips and transferred.":"Notice the small amount held between the fingers.",
    "Material appears to fill about half of the visible spoon before transfer.":"The spoon looks about half full.",
    "The visible spoon appears full before transfer.":"The spoon looks full.",
    "The spoon appears level before the ingredient is added.":"The spoon looks level.",
    "The material appears heaped above the spoon rim before transfer.":"The ingredient looks heaped on the spoon.",
    "A visible material appears to be poured.":"Watch how the ingredient is poured.",
}
def natural_cue(value):
    return _CUES.get(value,value) if isinstance(value,str) else value

def polish_recipe(raw):
    if raw.get("recipe_style")=="cookbook-v1": return copy.deepcopy(raw)
    recipe=copy.deepcopy(raw)
    recipe["recipe_style"]="cookbook-v1"
    amounts={}
    for item in recipe.get("ingredients",[]):
        amount=item.get("amount")
        name=item.get("name","")
        if isinstance(amount,str):
            item["amount"]=_capitalize(natural_text(amount))
            if item.get("quantity_confidence")=="confirm" or "(as heard; please confirm)" in amount:
                item["quantity_note"]="Double-check this amount in the recording."
            elif "(demonstrated amount; total not verified)" in amount:
                item["quantity_note"]="Approximate amount shown by the cook; the total may be different."
            elif "(observed addition; total not verified)" in amount:
                item["quantity_note"]="Approximate amount for the addition shown; the total may be different."
            elif "(spoken addition; total not verified)" in amount:
                item["quantity_note"]="Amount mentioned for this addition; the total may be different."
        if name.endswith(" (confirm)"):
            item["name"]=name[:-10]
            item["quantity_note"]=" ".join(x for x in (item.get("quantity_note"),"Check the ingredient name with the cook.") if x)
        item["visual_evidence"]=natural_cue(item.get("visual_evidence"))
        amounts[item.get("name","")]=item
    for step in recipe.get("steps",[]):
        old=step.get("instruction","")
        instructions=instruction_text(old)
        gesture=step.get("gesture")
        refs=step.get("audio_evidence") or []
        if "check spoken amount" in old.casefold() or any(a.get("quantity_confidence")=="confirm" for a in refs):
            step["quantity_note"]="Double-check the amount mentioned in the recording."
        elif isinstance(gesture,dict):
            if gesture.get("quantity_estimate") or gesture.get("observed_portion"):
                if gesture.get("kind")!="pinch":
                    step["quantity_note"]="Use the spoon in the video as a guide; its size is not specified."
                elif gesture.get("ingredient_source")!="speech":
                    step["quantity_note"]="Check which ingredient the cook is adding."
            elif gesture.get("kind") in {"pour","spoon_unclear"} and "spoon" in str(gesture.get("observation","")).casefold():
                step["quantity_note"]="The spoon's fill level isn't clear. Check the video for the amount."
        if isinstance(gesture,dict) and gesture.get("mode")=="demonstrated_portion":
            step["quantity_note"]="The cook shows this approximate amount with a gesture."
            if gesture.get("kind")!="pinch":
                step["quantity_note"]+=" The spoon size is not specified."
        if isinstance(gesture,dict) and gesture.get("ingredient_source")=="visual_or_unknown":
            extra="Check which ingredient the cook is adding."
            if extra not in step.get("quantity_note",""):
                step["quantity_note"]=" ".join(x for x in (step.get("quantity_note"),extra) if x)
        # Keep spicy-to-taste context even when the literal addition is paired with a visual transfer.
        if re.search(r"\bchili(?: powder)?\b", instructions,re.I) and "adjust to taste" not in instructions.casefold():
            if any(re.search(r"adjust (?:the )?chili(?: powder)? to your preferred spiciness",str(a.get("meaning","")),re.I) for a in refs):
                instructions+=" Adjust to taste."
        step["instruction"]=instructions
        step["visual_cue"]=natural_cue(step.get("visual_cue"))
        # Raw evidence objects are intentionally unchanged.
    qs=[]
    for q in recipe.get("questions",[]):
        m=re.fullmatch(r"How much (.+) is needed in total\?",q)
        if m:
            name=m.group(1)
            item=amounts.get(name,{})
            if item.get("quantity_confidence")=="confirm" and item.get("amount"):
                amt=item["amount"]
                if amt.startswith("About "): amt="about "+amt[6:]
                q=f"Was it {amt} of {name}?"
            else:
                q=f"How much {name} should I use?"
        elif q=="Can you confirm the cooking actions and appearance from the original video?":
            q="Are there any cooking steps missing from this draft?"
        qs.append(q)
    recipe["questions"]=qs
    # The user can inspect the original transcript and timestamps independently.
    return recipe
