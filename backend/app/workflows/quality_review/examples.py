from app.engine.contracts import Locale
from app.workflows.quality_review.contracts import (
    AcceptanceCriterion,
    Brief,
    FailureCase,
    Feature,
    Requirement,
    RequirementId,
    ReviewInput,
)

# Title, goal, then (requirement, given, when, then) for each supported requirement.
type Example = tuple[
    str,
    str,
    tuple[str, str, str, str],
    tuple[str, str, str, str],
    tuple[str, str, str, str],
    tuple[str, str],
]

EXAMPLES: dict[Locale, dict[Feature, Example]] = {
    "en": {
        "password_reset": (
            "Password reset",
            "Help users recover access to their account securely.",
            (
                "Send a reset link to the address on file.",
                "An account has a registered email",
                "The user requests a reset",
                "The system sends a one-time reset link to that address.",
            ),
            (
                "Expire unused links after 30 minutes.",
                "A reset link is 30 minutes old",
                "The user opens it",
                "The link is rejected and the password remains unchanged.",
            ),
            (
                "Revoke existing sessions after a reset.",
                "The user has an active session on another device",
                "They reset their password",
                "The other device must sign in again.",
            ),
            (
                "The submitted email does not match an account",
                "Show the same confirmation as for "
                "a registered address and send no email.",
            ),
        ),
        "order_cancellation": (
            "Order cancellation",
            "Let shoppers cancel an order before dispatch.",
            (
                "Allow cancellation for orders awaiting dispatch.",
                "An order is awaiting dispatch",
                "Its owner confirms cancellation",
                "The order changes to Cancelled and leaves the dispatch queue.",
            ),
            (
                "Confirm cancellation in order history.",
                "An order was cancelled",
                "The shopper opens order history",
                "The order is labelled Cancelled with its cancellation time.",
            ),
            (
                "Send an email receipt for the cancellation.",
                "The shopper has a registered email",
                "Cancellation succeeds",
                "The shopper receives one cancellation receipt for the order.",
            ),
            (
                "The order ships before the cancellation is confirmed",
                "Reject cancellation and show the current shipping status.",
            ),
        ),
        "notification_preferences": (
            "Notification preferences",
            "Give users control over optional notifications.",
            (
                "Save the user's email preference.",
                "Optional emails are enabled",
                "The user turns them off and saves",
                "Subsequent optional emails are suppressed.",
            ),
            (
                "Restore saved choices when the user returns.",
                "The user saved their preferences",
                "They reopen settings",
                "The switches match the saved values.",
            ),
            (
                "Let users opt out of optional push messages separately.",
                "Both email and push are enabled",
                "The user disables push and saves",
                "Optional push messages stop while email stays enabled.",
            ),
            (
                "Saving fails because the network is unavailable",
                "Keep the pending edits visible and offer a retry.",
            ),
        ),
    },
    "it": {
        "password_reset": (
            "Reimpostazione della password",
            "Aiutare gli utenti a recuperare l’accesso in sicurezza.",
            (
                "Inviare un link all’indirizzo registrato.",
                "L’account ha un indirizzo email registrato",
                "L’utente richiede la reimpostazione",
                "Il sistema invia un link monouso a quell’indirizzo.",
            ),
            (
                "Far scadere i link inutilizzati dopo 30 minuti.",
                "Sono passati 30 minuti dalla creazione del link",
                "L’utente apre il link",
                "Il link viene rifiutato e la password resta invariata.",
            ),
            (
                "Revocare le sessioni attive dopo la reimpostazione.",
                "L’utente ha una sessione attiva su un altro dispositivo",
                "Reimposta la password",
                "L’altro dispositivo deve accedere di nuovo.",
            ),
            (
                "L’indirizzo inserito non corrisponde a un account",
                "Mostrare la stessa conferma prevista per "
                "un indirizzo registrato senza inviare email.",
            ),
        ),
        "order_cancellation": (
            "Annullamento dell’ordine",
            "Consentire ai clienti di annullare un ordine prima della spedizione.",
            (
                "Consentire l’annullamento prima della spedizione.",
                "Un ordine è in attesa di spedizione",
                "Il cliente conferma l’annullamento",
                "L’ordine passa allo stato Annullato ed esce dalla coda di spedizione.",
            ),
            (
                "Confermare l’annullamento nello storico ordini.",
                "Un ordine è stato annullato",
                "Il cliente apre lo storico ordini",
                "L’ordine risulta Annullato e mostra l’ora di annullamento.",
            ),
            (
                "Inviare una ricevuta di annullamento via email.",
                "Il cliente ha un indirizzo email registrato",
                "L’annullamento va a buon fine",
                "Il cliente riceve una sola ricevuta di annullamento per l’ordine.",
            ),
            (
                "L’ordine viene spedito prima della conferma",
                "Rifiutare l’annullamento e mostrare "
                "lo stato attuale della spedizione.",
            ),
        ),
        "notification_preferences": (
            "Preferenze di notifica",
            "Dare agli utenti il controllo sulle notifiche facoltative.",
            (
                "Salvare la preferenza relativa alle email.",
                "Le email facoltative sono attive",
                "L’utente le disattiva e salva",
                "Le email facoltative successive non vengono inviate.",
            ),
            (
                "Ripristinare le scelte salvate al ritorno dell’utente.",
                "L’utente ha salvato le preferenze",
                "Riapre le impostazioni",
                "Gli interruttori rispecchiano i valori salvati.",
            ),
            (
                "Consentire di disattivare separatamente "
                "le notifiche push facoltative.",
                "Email e push sono attive",
                "L’utente disattiva le push e salva",
                "Le push facoltative si interrompono e le email restano attive.",
            ),
            (
                "Il salvataggio fallisce perché la rete non è disponibile",
                "Mantenere visibili le modifiche e consentire un nuovo tentativo.",
            ),
        ),
    },
    "pt-BR": {
        "password_reset": (
            "Redefinição de senha",
            "Ajudar usuários a recuperar o acesso à conta com segurança.",
            (
                "Enviar um link de redefinição ao endereço cadastrado.",
                "A conta tem um e-mail cadastrado",
                "O usuário solicita a redefinição",
                "O sistema envia um link de uso único para esse endereço.",
            ),
            (
                "Expirar links não utilizados após 30 minutos.",
                "O link foi criado há 30 minutos",
                "O usuário abre o link",
                "O link é recusado e a senha permanece a mesma.",
            ),
            (
                "Revogar sessões existentes após a redefinição.",
                "O usuário tem uma sessão ativa em outro dispositivo",
                "Ele redefine a senha",
                "O outro dispositivo precisa entrar novamente.",
            ),
            (
                "O e-mail informado não corresponde a nenhuma conta",
                "Mostrar a mesma confirmação de um "
                "endereço cadastrado sem enviar e-mail.",
            ),
        ),
        "order_cancellation": (
            "Cancelamento de pedido",
            "Permitir que clientes cancelem pedidos antes do envio.",
            (
                "Permitir o cancelamento de pedidos que aguardam envio.",
                "Um pedido aguarda envio",
                "O cliente confirma o cancelamento",
                "O pedido muda para Cancelado e sai da fila de envio.",
            ),
            (
                "Confirmar o cancelamento no histórico de pedidos.",
                "Um pedido foi cancelado",
                "O cliente abre o histórico",
                "O pedido aparece como Cancelado, com o horário do cancelamento.",
            ),
            (
                "Enviar um comprovante de cancelamento por e-mail.",
                "O cliente tem um e-mail cadastrado",
                "O cancelamento é confirmado",
                "O cliente recebe um único comprovante de cancelamento para o pedido.",
            ),
            (
                "O pedido é enviado antes da confirmação do cancelamento",
                "Recusar o cancelamento e mostrar o status atual do envio.",
            ),
        ),
        "notification_preferences": (
            "Preferências de notificação",
            "Dar aos usuários controle sobre notificações opcionais.",
            (
                "Salvar a preferência de e-mail do usuário.",
                "E-mails opcionais estão ativos",
                "O usuário os desativa e salva",
                "Os e-mails opcionais deixam de ser enviados.",
            ),
            (
                "Restaurar as preferências salvas quando o usuário voltar.",
                "O usuário salvou suas preferências",
                "Ele reabre as configurações",
                "Os controles mostram os valores salvos.",
            ),
            (
                "Permitir desativar notificações push opcionais separadamente.",
                "E-mail e push estão ativos",
                "O usuário desativa push e salva",
                "As notificações push opcionais param e o e-mail permanece ativo.",
            ),
            (
                "O salvamento falha porque a rede está indisponível",
                "Manter as alterações visíveis e oferecer uma nova tentativa.",
            ),
        ),
    },
}

REQUIREMENTS: tuple[RequirementId, ...] = ("primary", "secondary", "optional")


def make_brief(value: ReviewInput, locale: Locale) -> Brief:
    title, goal, primary, secondary, optional, failure = EXAMPLES[locale][value.feature]
    rows = (
        (primary, secondary, optional)
        if value.include_optional
        else (primary, secondary)
    )
    return Brief(
        title=title,
        goal=value.goal or goal,
        requirements=[
            Requirement(id=key, text=row[0]) for key, row in zip(REQUIREMENTS, rows)
        ],
        examples=[
            AcceptanceCriterion(
                requirement_id=key, given=row[1], when=row[2], then=row[3]
            )
            for key, row in zip(REQUIREMENTS, rows)
        ],
        failure_example=FailureCase(
            id="failure", condition=failure[0], expected_behavior=failure[1]
        ),
    )


# Issue descriptions and concrete revision actions are captured in the run locale.
FEEDBACK = {
    "en": {
        "requirement": ("The draft omits a requirement.", "Add this requirement"),
        "criterion": (
            "A requirement has no acceptance criterion.",
            "Add a Given / When / Then check for this requirement",
        ),
        "failure": (
            "The draft covers the happy path only.",
            "Specify the system response when this happens",
        ),
        "scope": (
            "The draft includes work outside the feature brief.",
            "Remove the unrequested requirement and its checks.",
        ),
        "consistency": (
            "A requirement or its check appears more than once.",
            "Keep one requirement and one check for it.",
        ),
    },
    "it": {
        "requirement": ("La bozza omette un requisito.", "Aggiungi questo requisito"),
        "criterion": (
            "Un requisito non ha un criterio di accettazione.",
            "Aggiungi una verifica Dato / Quando / Allora per questo requisito",
        ),
        "failure": (
            "La bozza copre solo il percorso ideale.",
            "Specifica la risposta del sistema in questo caso",
        ),
        "scope": (
            "La bozza include attività fuori ambito.",
            "Rimuovi il requisito non richiesto e le relative verifiche.",
        ),
        "consistency": (
            "Un requisito o la sua verifica compare più volte.",
            "Mantieni una sola occorrenza del requisito e della sua verifica.",
        ),
    },
    "pt-BR": {
        "requirement": ("A especificação omite um requisito.", "Inclua este requisito"),
        "criterion": (
            "Um requisito não tem critério de aceitação.",
            "Adicione uma verificação Dado / Quando / Então para este requisito",
        ),
        "failure": (
            "A especificação cobre apenas o fluxo ideal.",
            "Especifique a resposta do sistema neste caso",
        ),
        "scope": (
            "A especificação inclui trabalho fora do escopo.",
            "Remova o requisito que não foi solicitado e suas verificações.",
        ),
        "consistency": (
            "Um requisito ou sua verificação aparece mais de uma vez.",
            "Mantenha uma ocorrência do requisito e de sua verificação.",
        ),
    },
}
