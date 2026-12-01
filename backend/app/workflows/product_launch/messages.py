from app.engine.contracts import Locale

FINDINGS: dict[Locale, dict[str, str]] = {
    "en": {
        "premium": (
            "Pricing exceeds the median comparable offer. Test willingness to pay."
        ),
        "competitive": "Pricing is at or below the median comparable offer.",
        "profitable": (
            "The base case covers operating costs and the initial investment."
        ),
        "loss": "The base case does not recover all costs in the first year.",
        "language_learning": (
            "Track learner retention after the initial onboarding period."
        ),
        "productivity": "Test whether teams keep using the product after the trial.",
        "small_business": "Pilot integrations with a few customers before expanding.",
        "optimistic": (
            "Demand is more than 20% above the fictional baseline. Validate "
            "acquisition."
        ),
        "commitment": (
            "Upfront investment exceeds one year of recurring fixed costs. Stage "
            "spending."
        ),
        "go": (
            "Proceed with a staged launch. The downside case covers first-year costs."
        ),
        "conditional_go": (
            "Run a pilot before committing. Validate demand, pricing and exposure "
            "to loss."
        ),
        "no_go": (
            "Revise pricing, demand or costs before launching. The base case loses "
            "money."
        ),
        "insufficient": (
            "Defer the launch decision until the missing specialist analysis is "
            "available."
        ),
    },
    "it": {
        "premium": (
            "Il prezzo supera la mediana delle offerte comparabili. Verifica la "
            "disponibilità a pagare."
        ),
        "competitive": (
            "Il prezzo è pari o inferiore alla mediana delle offerte comparabili."
        ),
        "profitable": (
            "Lo scenario base copre i costi operativi e l’investimento iniziale."
        ),
        "loss": "Lo scenario base non copre tutti i costi nel primo anno.",
        "language_learning": (
            "Misura quanti studenti continuano a usare il prodotto dopo l’avvio."
        ),
        "productivity": (
            "Verifica se i team continuano a usare il prodotto dopo la prova."
        ),
        "small_business": (
            "Prova le integrazioni con pochi clienti prima di ampliare il lancio."
        ),
        "optimistic": (
            "La domanda supera del 20% la base fittizia. Verifica l’acquisizione di "
            "clienti."
        ),
        "commitment": (
            "L’investimento iniziale supera un anno di costi fissi. Distribuisci la "
            "spesa per fasi."
        ),
        "go": (
            "Procedi con un lancio graduale. Lo scenario sfavorevole copre i costi "
            "del primo anno."
        ),
        "conditional_go": (
            "Avvia un progetto pilota. Verifica domanda, prezzo e rischio di perdita."
        ),
        "no_go": (
            "Rivedi prezzo, domanda o costi prima del lancio. Lo scenario base "
            "genera una perdita."
        ),
        "insufficient": (
            "Rimanda la decisione finché non sarà disponibile l’analisi mancante."
        ),
    },
    "pt-BR": {
        "premium": (
            "O preço supera a mediana das ofertas comparáveis. Teste a disposição a "
            "pagar."
        ),
        "competitive": "O preço é igual ou inferior à mediana das ofertas comparáveis.",
        "profitable": (
            "O cenário base cobre os custos operacionais e o investimento inicial."
        ),
        "loss": "O cenário base não cobre todos os custos no primeiro ano.",
        "language_learning": (
            "Acompanhe a retenção de alunos após o período de introdução."
        ),
        "productivity": (
            "Verifique se as equipes continuam usando o produto após o teste."
        ),
        "small_business": (
            "Teste as integrações com poucos clientes antes de ampliar o lançamento."
        ),
        "optimistic": (
            "A demanda está mais de 20% acima da base fictícia. Valide a aquisição "
            "de clientes."
        ),
        "commitment": (
            "O investimento inicial supera um ano de custos fixos. Distribua os "
            "gastos em etapas."
        ),
        "go": (
            "Avance com um lançamento gradual. O cenário desfavorável cobre os "
            "custos do primeiro ano."
        ),
        "conditional_go": (
            "Faça um piloto antes de investir. Valide demanda, preço e risco de perda."
        ),
        "no_go": (
            "Revise preço, demanda ou custos antes do lançamento. O cenário base "
            "apresenta prejuízo."
        ),
        "insufficient": (
            "Adie a decisão de lançamento até que a análise ausente esteja disponível."
        ),
    },
}
