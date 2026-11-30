import { setLocale } from "./actions";
import { getLocale, languages, messages } from "./locale";
import { ThemeSelect } from "./theme";

export default async function Home() {
  const locale = await getLocale();
  const copy = messages[locale];

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-5xl flex-col px-6 py-8 sm:px-12">
      <header className="flex flex-wrap items-center justify-between gap-5">
        <form action={setLocale} className="language" aria-label={copy.language}>
          {Object.entries(languages).map(([code, name]) => (
            <button
              key={code}
              type="submit"
              name="locale"
              value={code}
              lang={code}
              aria-pressed={locale === code}
            >
              {name}
            </button>
          ))}
        </form>
        <ThemeSelect labels={copy} />
      </header>

      <section className="my-auto py-16">
        <p className="status mb-5">{copy.status}</p>
        <h1 className="text-5xl leading-tight font-semibold tracking-tight sm:text-7xl">
          AgentFlow Lab
        </h1>
        <p className="description mt-4 max-w-xl text-lg sm:text-xl">{copy.description}</p>
        <p className="mode mt-8">{copy.liveDisabled}</p>
      </section>
    </main>
  );
}
