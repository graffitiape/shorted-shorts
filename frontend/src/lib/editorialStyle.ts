export const editorialStyles = {
  journalistic: { label: "Journalistic", hint: "Report the key facts in a neutral voice." },
  curiosity: { label: "Curiosity", hint: "Open with a surprising detail or a question the story answers." },
  bold: { label: "Bold", hint: "Lead with the strongest point in short, direct sentences." },
  human: { label: "Human", hint: "Show how the story affects people in everyday life." },
  investigative: { label: "Investigative", hint: "Examine the evidence and flag what remains unclear." },
  explainer: { label: "Explainer", hint: "Break down what changed and why it matters in plain language." },
}

export type EditorialStyle = keyof typeof editorialStyles
export const defaultEditorialStyle: EditorialStyle = "curiosity"
