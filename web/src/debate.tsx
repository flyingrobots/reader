import { Fragment, useEffect, useState } from "react";
import { Button } from "./components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "./components/ui/collapsible";
import {
  ArrowRight,
  ChevronRight,
  FileText,
  Waypoints,
  Scale,
  Newspaper,
  Columns2,
  History,
  Users,
  BookOpen,
  Eye,
  EyeOff,
  MessageCircle,
} from "lucide-react";

type Item = {
  view: string;
  label: string;
  path: string;
  seat?: string;
  round?: number;
  title?: string;
  description?: string;
  quote?: string;
  kicker?: string;
  arc?: string[][];
  draft?: boolean;
};
type Edition = {
  title: string;
  date: string;
  headline: string;
  intro?: string;
  rulingTitle?: string;
  nextStep?: string;
  summary: string;
  items: Item[];
  seats: { id: string; name: string; model: string }[];
  cases: string[][];
  questions: { label: string; text: string; answers: string[] }[];
};
type Props = {
  slug: string;
  edition: Edition;
  item: Item;
  full?: "compare" | "ruling";
  go: (item: Item, full?: "compare" | "ruling") => void;
  hidden: boolean;
  toggle: () => void;
  chat: () => void;
  mask: (text: string) => string;
};
const tabs = [
  ["front", "Front page"],
  ["timeline", "Timeline"],
  ["compare", "Compare"],
  ["ruling", "Ruling"],
  ["replay", "Replay"],
  ["profiles", "Profiles"],
];

export function Commentary({ note }: { note: string[] }) {
  return (
    <Collapsible className="debate-note relative font-sans text-sm text-primary leading-relaxed my-3 lg:my-0 lg:[&>button]:absolute lg:[&>button]:right-[calc(100%+6px)] lg:[&>button]:top-0 lg:[&>button]:size-8 lg:[&>button]:p-0">
      <CollapsibleTrigger render={<Button size="sm" variant="outline" />}>
        <MessageCircle />{" "}
        <span className="lg:sr-only">Editor’s commentary</span>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <strong>{note[0]}</strong>
        <p>{note[1]}</p>
      </CollapsibleContent>
    </Collapsible>
  );
}

// Reader remounts the edition for every full submission, including history
// navigation. Keep the comparison associated with that document in this pane.
const comparisons = new Map<
  string,
  { pair: number[]; index: number; expanded: boolean; round: number }
>();
function Comparison({ edition, mask, go, item, hidden, slug }: Props) {
  const key = (i: Item) =>
    JSON.stringify([
      slug,
      i.path,
      i.round,
      i.seat,
      edition.seats.map((s) => s.id),
    ]);
  const saved = comparisons.get(key(item));
  const initial = edition.seats.findIndex((s) => s.id === item.seat);
  const [index, pick] = useState(saved?.index ?? 0),
    [pair, change] = useState(
      saved?.pair ??
        [Math.max(initial, 0), initial > 0 ? 0 : 1].slice(
          0,
          edition.seats.length,
        ),
    );
  const [round, setRound] = useState(saved?.round || item.round || 1);
  const question = edition.questions[index] || edition.questions[0];
  const submission = (seat: number) =>
    edition.items.find(
      (i) =>
        i.view === "compare" &&
        i.seat === edition.seats[seat]?.id &&
        i.round === round,
    );
  const [expanded, expand] = useState(saved?.expanded ?? false);
  const sourceKey = key(item);
  useEffect(() => {
    comparisons.set(sourceKey, { pair, index, expanded, round });
  }, [sourceKey, pair, index, expanded, round]);
  return (
    <section>
      <div className={options + " border-y border-border py-3"}>
        {["Proposals", "Cross-examination", "Challenges"].map((label, n) => (
          <Button
            key={label}
            size="sm"
            variant={round === n + 1 ? "secondary" : "ghost"}
            aria-pressed={round === n + 1}
            onClick={() => setRound(n + 1)}
          >
            0{n + 1}　{label}
          </Button>
        ))}
      </div>
      {round === 3 && question && (
        <>
          <small>Judicial questions</small>
          <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
            {edition.questions.map(({ label }, i) => (
              <Button
                size="sm"
                key={label}
                variant={i === index ? "default" : "ghost"}
                aria-pressed={i === index}
                onClick={() => {
                  pick(i);
                  expand(false);
                }}
              >
                {mask(label)}
              </Button>
            ))}
          </div>
          <h3 className="font-serif text-3xl leading-tight tracking-tight my-4">
            {mask(question.text)}
          </h3>
        </>
      )}
      <div className="debate-pair grid md:grid-cols-2 gap-6 my-5 py-3 border-b border-border [&_p]:font-serif [&_p]:text-xl [&_p]:leading-normal">
        {pair.map((seat, j) => (
          <section
            key={j}
            className="min-w-0 flex flex-col p-5 bg-card border border-border border-t-4 rounded-md"
            style={{ borderTopColor: paper[seat % 4] }}
          >
            <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
              {edition.seats.map(({ id, name }, i) => (
                <Button
                  key={id}
                  size="sm"
                  variant={seat === i ? "default" : "outline"}
                  aria-pressed={seat === i}
                  onClick={() => {
                    const next = [...pair];
                    if (pair[1 - j] === i) next[1 - j] = seat;
                    next[j] = i;
                    change(next);
                  }}
                >
                  {hidden ? "Seat " + mask(id) : name}
                </Button>
              ))}
            </div>
            <div className="border-t border-border pt-4 mb-5">
              {(round !== 3 || !question) && (
                <h3 className="text-2xl font-serif font-bold mb-2">
                  {mask(submission(seat)?.title || "")}
                </h3>
              )}
              <p className={expanded ? "" : "line-clamp-8"}>
                {mask(
                  round === 3 && question
                    ? question.answers[seat] || ""
                    : submission(seat)?.description || "",
                )}
              </p>
            </div>
            <div className="mt-auto flex gap-2 flex-wrap">
              <Button
                className="text-white"
                style={{ background: paper[seat % 4] }}
                disabled={!submission(seat)}
                aria-pressed={item === submission(seat)}
                onClick={() => {
                  const next = submission(seat);
                  if (next) {
                    comparisons.set(key(next), {
                      pair,
                      index,
                      expanded,
                      round,
                    });
                    go(next, "compare");
                  }
                }}
              >
                Full submission <ArrowRight />
              </Button>
              {round === 3 && question && (
                <Button
                  variant="ghost"
                  aria-expanded={expanded}
                  onClick={() => expand(!expanded)}
                >
                  {expanded ? "Collapse" : "Expand both"}
                </Button>
              )}
            </div>
          </section>
        ))}
      </div>
    </section>
  );
}

export function Debate(props: Props) {
  const { edition: e, item, go, hidden, toggle, chat, mask } = props;
  const choices = e.items.filter((i) => i.view === item.view);
  const option = (i: Item, label = i.label) => (
    <Button
      key={e.items.indexOf(i)}
      size="sm"
      variant={i === item ? "default" : "outline"}
      aria-pressed={
        i.view === "ruling" || i.view === "compare" ? undefined : i === item
      }
      onClick={() =>
        go(i, i.view === "ruling" || i.view === "compare" ? i.view : undefined)
      }
    >
      {mask(label)}
    </Button>
  );
  const unpaired = choices.filter(
    (i) =>
      !e.seats.some((s) => s.id === i.seat) ||
      !i.round ||
      ![1, 2, 3].includes(i.round) ||
      choices.some(
        (other) =>
          other !== i && other.seat === i.seat && other.round === i.round,
      ),
  );
  const timeline = item.view === "timeline",
    profile = item.view === "profiles";
  const seat = e.seats.find((s) => s.id === item.seat);
  const view = props.full || item.view;
  return (
    <section
      className={
        "debate bg-background text-foreground font-sans text-[15px] leading-relaxed wrap-anywhere [--border:color-mix(in_srgb,var(--foreground)_20%,transparent)] [--input:var(--border)] [--secondary:color-mix(in_srgb,var(--primary)_14%,var(--background))] [--secondary-foreground:var(--primary)] [--accent:var(--secondary)] [--accent-foreground:var(--primary)] [--primary-foreground:var(--background)] [&_small]:text-[11px] [&_small]:font-mono [&_small]:text-primary [&_small]:uppercase [&_small]:tracking-widest [&_small]:font-bold " +
        themes[view]
      }
      aria-label="Debate edition"
    >
      <div className="mx-auto w-[92%] max-w-[1320px] pt-4">
        <nav
          className="flex items-center gap-1.5 flex-wrap justify-start sm:justify-center border-b border-border pb-4 mb-4"
          aria-label="Debate views"
        >
          <span className="mr-auto font-serif text-xl font-bold flex items-center gap-2">
            <BookOpen className="text-primary" />
            Reader
          </span>
          {tabs.map(([view, label], n) => {
            const Icon = [
              Newspaper,
              Waypoints,
              Columns2,
              Scale,
              History,
              Users,
            ][n];
            const first = e.items.find((i) => i.view === view);
            return first ? (
              <Button
                key={view}
                size="sm"
                variant={
                  view === (props.full || item.view) ? "secondary" : "ghost"
                }
                aria-pressed={view === (props.full || item.view)}
                onClick={() =>
                  go(props.full === view && item.view === view ? item : first)
                }
              >
                <Icon />
                {label}
              </Button>
            ) : null;
          })}
          <Button
            size="sm"
            className="sm:ml-auto"
            variant="outline"
            onClick={toggle}
          >
            {hidden ? <Eye /> : <EyeOff />}
            {hidden ? "Reveal" : "Hide"} identities
          </Button>
          <Button
            size="sm"
            variant="ghost"
            title={
              e.items.some(
                (i) => i.view === "ruling" && i.label === "Council report",
              )
                ? "Chat about the council report"
                : "Chat about this article"
            }
            onClick={chat}
          >
            <MessageCircle />
            Ask the librarians
          </Button>
        </nav>
      </div>
      <div className="mx-auto max-w-[1120px] w-[92%] pb-6">
        {props.full ? (
          <Button
            variant="outline"
            onClick={() =>
              go(
                item.view === props.full
                  ? item
                  : e.items.find((i) => i.view === props.full) || item,
              )
            }
          >
            Back to {props.full === "compare" ? "comparison" : "ruling"}
          </Button>
        ) : (
          <>
            {timeline && <Timeline {...props} />}
            {view === "front" && <Front {...props} />}
            {view === "replay" && <Replay {...props} />}
            {(view === "compare" || profile || view === "ruling") && (
              <>
                <div className="mt-8">
                  <small>
                    {mask(e.title)}　/　{mask(e.date)}
                  </small>
                  <h1 className={titleStyle}>
                    {profile
                      ? "Council profiles"
                      : view === "compare"
                        ? "Side by side"
                        : mask(e.rulingTitle || "Final disposition")}
                  </h1>
                </div>
                {view === "compare" && (
                  <>
                    {e.seats.length > 0 && (
                      <>
                        <p className="mb-6">
                          Choose two seats to compare their answers.
                        </p>

                        <Comparison {...props} />
                      </>
                    )}
                    <div className={options}>
                      {unpaired.map((i) => option(i))}
                    </div>
                  </>
                )}
                {view === "ruling" && (
                  <>
                    <p className="text-lg">{mask(e.headline)}</p>
                    <Ruling {...props} />
                    {e.nextStep && (
                      <div className="rounded-lg bg-[#222b38] text-white px-7 py-5 text-2xl font-serif">
                        {mask(e.nextStep)}
                      </div>
                    )}
                  </>
                )}
                {view !== "compare" && (
                  <div className={options}>{choices.map((i) => option(i))}</div>
                )}
                {profile && (
                  <>
                    {" "}
                    {profile && seat && !hidden && (
                      <small>
                        {seat.name} · {seat.model}
                      </small>
                    )}
                    {item.kicker && <small>{mask(item.kicker)}</small>}
                    {item.title && (
                      <h3 className="font-serif text-3xl leading-tight tracking-tight my-4">
                        {mask(item.title)}
                      </h3>
                    )}
                    {item.quote && (
                      <blockquote className="font-serif text-3xl italic leading-tight my-4 text-primary">
                        {mask(item.quote)}
                      </blockquote>
                    )}
                    {item.description && <p>{mask(item.description)}</p>}
                    {item.arc && (
                      <div className="debate-arc my-8 ml-2 border-l border-primary pl-6 max-w-3xl">
                        {item.arc.map(([title, text], n) => (
                          <section
                            key={title}
                            className="relative pb-6 before:absolute before:top-2 before:-left-[29px] before:size-2 before:rounded-full before:bg-primary"
                          >
                            <small>
                              {n < 3 ? "Round 0" + (n + 1) : "Afterward"}
                            </small>
                            <h3 className="font-serif text-2xl my-1">
                              {mask(title)}
                            </h3>
                            <p>{mask(text)}</p>
                          </section>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </>
            )}
          </>
        )}{" "}
      </div>
    </section>
  );
}
function Layers() {
  return (
    <svg
      className="w-[32%] max-w-80 hidden sm:block"
      viewBox="0 0 400 188"
      aria-hidden="true"
    >
      {[0, 1, 2, 3].map((n) => (
        <g
          key={n}
          transform={
            "translate(196 " + (101 - 19 * n) + ") scale(1 .39) rotate(45)"
          }
          stroke={["#62b9fa", "#fcbd68", "#bf9dfa", "#62e5c0"][n]}
          fill="#0c2034"
          strokeWidth="1.7"
        >
          <rect width="142" height="142" x="-65" y="-65" />
          {Array.from({ length: 9 }, (_, j) => (
            <path
              key={j}
              opacity=".42"
              d={
                "M-65 " + (j * 14 - 51) + "h142 M" + (j * 14 - 51) + " -65v142"
              }
            />
          ))}
          <path
            fill="none"
            strokeWidth="3"
            d="M-50 -39h72v30h38 M-34 55V8H7V-9H22"
          />
          {[
            [-50, -39],
            [60, -9],
            [-34, 55],
          ].map(([x, y]) => (
            <circle key={x} cx={x} cy={y} r="5" fill="currentColor" />
          ))}
        </g>
      ))}
      <path
        d="M97 47V128 M298 47V128 M196 0V184 M38 87H350"
        stroke="currentColor"
        strokeDasharray="2 5"
        opacity=".5"
      />
    </svg>
  );
}
const ink = ["#79c6ff", "#ffc579", "#caa7ff", "#72e2c8"];
const paper = ["#255989", "#864817", "#66409c", "#066b5c"];
const themes: Record<string, string> = {
  front:
    "[--background:#faf7ee] [--foreground:#23251f] [--primary:#9a321c] [--card:#fffdf7]",
  timeline:
    "[--background:#0a1726] [--foreground:#edf5ff] [--primary:#78e4cc] [--card:#112438]",
  compare:
    "[--background:#faf8f1] [--foreground:#182b28] [--primary:#08685b] [--card:#fffefa]",
  ruling:
    "[--background:#f0efec] [--foreground:#202632] [--primary:#a43016] [--card:#ffffff]",
  replay:
    "[--background:#211e26] [--foreground:#fff3dd] [--primary:#ffbd88] [--card:#312a35]",
  profiles:
    "[--background:#fffdf5] [--foreground:#262722] [--primary:#963b19] [--card:#fffefa]",
};

const titleStyle =
  "font-serif text-[clamp(36px,4.3vw,62px)] leading-none tracking-tight my-3 text-balance";
const options =
  "flex gap-2 flex-wrap items-center my-4 [&_button]:h-auto [&_button]:whitespace-normal";
function Timeline({ edition: e, item, hidden, go, mask }: Props) {
  const choices = e.items.filter((i) => i.view === "timeline");
  const common = choices.filter((i) => !i.seat);
  const drafts = choices.filter(
    (i) => i.draft && i.seat === item.seat && i.round === item.round,
  );
  return (
    <>
      <div className="flex items-center justify-between py-4">
        <div>
          <small>{mask(e.date)}</small>
          <h1 className={titleStyle}>{mask(e.title)}</h1>
          <div className="opacity-85">{mask(e.intro || e.summary)}</div>
        </div>
        <Layers />
      </div>
      <section className="debate-map rounded-xl border border-border bg-card overflow-hidden">
        <div className="flex flex-wrap justify-between items-center p-4 border-b border-border">
          <b>Debate timeline</b>
          <span className="text-xs opacity-80">
            {e.seats.length} seats　·　3 rounds　·　
            {choices.filter((i) => i.seat && !i.draft).length} submissions
          </span>
        </div>
        <div className="bg-[radial-gradient(#ffffff14_1px,transparent_1px)] bg-size-[18px_18px] p-2 sm:p-5">
          <div className="grid grid-cols-7 text-center text-[9px] sm:text-xs uppercase font-mono tracking-wide opacity-80">
            {[
              "Seats",
              "Brief",
              "01 / Propose",
              "02 / Examine",
              "Synthesis",
              "03 / Challenge",
              "Ruling",
            ].map((v, i) => (
              <div key={v}>
                <span className="hidden md:inline">{v}</span>
                <span className="md:hidden">
                  {["Seat", "Start", "R1", "R2", "Draft", "R3", "End"][i]}
                </span>
              </div>
            ))}
          </div>
          <div
            className="grid grid-cols-7 relative mt-3 place-items-center"
            style={{
              gridTemplateRows:
                "repeat(" + Math.max(1, e.seats.length) + ",56px)",
            }}
          >
            <svg
              className="absolute h-full w-[71.4286%] left-[21.4286%] pointer-events-none"
              viewBox="0 0 1000 200"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              {e.seats.map((s, n) => {
                const y = ((n + 0.5) * 200) / e.seats.length;
                return (
                  <path
                    key={s.id}
                    d={`M0 100 C80 100 95 ${y} 200 ${y} H400 C500 ${y} 500 100 600 100 S700 ${y} 800 ${y} S920 100 1000 100`}
                    fill="none"
                    stroke={ink[n % 4]}
                    opacity={item.seat === s.id ? 1 : 0.55}
                    strokeWidth={item.seat === s.id ? 4 : 2}
                  />
                );
              })}
            </svg>
            {e.seats.map((s, n) => {
              const color = ink[n % 4],
                profile = e.items.find(
                  (i) => i.view === "profiles" && i.seat === s.id,
                );
              return (
                <Fragment key={s.id}>
                  <Button
                    variant="ghost"
                    className="px-0 gap-2 col-start-1"
                    style={{ gridRow: n + 1, color }}
                    disabled={!profile}
                    onClick={() => profile && go(profile)}
                  >
                    <span className="grid place-items-center size-8 rounded-full border bg-card font-serif">
                      {mask(s.id)}
                    </span>
                    <span className="hidden sm:block text-foreground">
                      {hidden ? "Seat " + mask(s.id) : s.name}
                    </span>
                  </Button>
                  {choices
                    .filter((i) => i.seat === s.id && !i.draft)
                    .map((i) => {
                      const active = i === item;
                      return (
                        <Button
                          key={i.label}
                          variant="outline"
                          aria-pressed={active}
                          className="relative rounded-full size-9 sm:size-10 font-mono font-bold px-0 aria-[pressed=false]:bg-card!"
                          style={{
                            gridColumn: [3, 4, 6][(i.round || 1) - 1],
                            gridRow: n + 1,
                            borderColor: color,
                            color: active ? "var(--background)" : color,
                            background: active ? color : undefined,
                            boxShadow: active
                              ? "0 0 22px " + color + "88"
                              : undefined,
                          }}
                          onClick={() => go(i)}
                        >
                          {mask(i.label)}
                        </Button>
                      );
                    })}
                </Fragment>
              );
            })}
            {common.map((i, n) => {
              const Icon = [FileText, Waypoints, Scale][n] || FileText;
              return (
                <Button
                  key={i.label}
                  aria-label={mask(i.label)}
                  title={mask(i.label)}
                  aria-pressed={i === item}
                  variant={i === item ? "default" : "outline"}
                  className="relative row-span-full size-9 sm:size-12 aria-[pressed=false]:bg-card! aria-pressed:bg-primary!"
                  style={{ gridColumn: [2, 5, 7][n] }}
                  onClick={() => go(i)}
                >
                  <Icon className="size-5" />
                </Button>
              );
            })}
          </div>
        </div>
      </section>
      <div className="flex items-center gap-3 py-5 mt-5 border-y border-border flex-wrap">
        <small>{mask(item.label)}</small>
        <strong>{mask(item.title || item.label)}</strong>
        {drafts.map((i) => (
          <Button
            key={i.label}
            variant="outline"
            size="sm"
            onClick={() => go(i)}
          >
            {mask(i.label)}
          </Button>
        ))}
      </div>
    </>
  );
}
const findingByEdition = new Map<string, number>();
function Ruling({ edition: e, mask, go, slug }: Props) {
  const [selected, pick] = useState(
      Math.max(
        0,
        Math.min(findingByEdition.get(slug) ?? 0, e.cases.length - 1),
      ),
    ),
    entry = e.cases[selected];
  if (!entry) return null;
  const challenge = e.items.find(
    (i) => i.view === "timeline" && i.seat === entry[0] && i.round === 3,
  );
  return (
    <div className="grid md:grid-cols-[1fr_2fr] gap-5 my-6">
      <div className="grid gap-2">
        {e.cases.map(([seat, label, code], i) => (
          <Button
            key={code + label}
            variant="outline"
            aria-pressed={selected === i}
            className="h-auto py-4 px-4 text-left whitespace-normal justify-start aria-pressed:bg-[#222b38] aria-pressed:text-white"
            onClick={() => {
              findingByEdition.set(slug, i);
              pick(i);
            }}
          >
            <span className="rounded-full border size-8 shrink-0 grid place-items-center">
              {mask(seat)}
            </span>
            <span>
              <span className="block text-xs font-mono">{mask(code)}</span>
              {mask(label)}
            </span>
            <ChevronRight className="ml-auto" />
          </Button>
        ))}
      </div>
      <div className="rounded-xl bg-card border border-border p-6 sm:p-9">
        <small>
          {mask(entry[2])}　/　Seat {mask(entry[0])}
        </small>
        <h3 className="font-serif text-4xl my-3">{mask(entry[1])}</h3>
        <p className="font-serif text-xl border-b border-border pb-6 mb-6">
          {mask(entry[3])}
        </p>
        <small>Judge’s ruling</small>
        <p className="font-serif text-xl my-4">{mask(entry[4])}</p>
        {challenge && (
          <Button onClick={() => go(challenge, "ruling")}>
            Read challenge <ArrowRight />
          </Button>
        )}
      </div>
    </div>
  );
}
function Replay({ edition: e, item, go, mask }: Props) {
  const list = e.items.filter((i) => i.view === "replay"),
    index = list.indexOf(item);
  return (
    <div className="py-6">
      <div className="flex justify-between">
        <small>{mask(e.title)}　/　A guided reading</small>
        <b>
          {index + 1} of {list.length}
        </b>
      </div>
      <div className="flex gap-1">
        {list.map((i, n) => (
          <Button
            variant="ghost"
            key={i.label}
            aria-label={mask(i.label)}
            aria-pressed={i === item}
            title={mask(i.title || i.label)}
            className="flex-1 min-w-0 p-0"
            onClick={() => go(i)}
          >
            <span
              className={
                "w-full h-1 " + (n <= index ? "bg-primary" : "bg-foreground/20")
              }
            />
          </Button>
        ))}
      </div>
      <div className="grid md:grid-cols-2 items-center gap-8 md:gap-16 my-9">
        <div>
          <small>{mask(item.kicker || item.label)}</small>
          <h2 className="font-serif text-[clamp(44px,6vw,78px)] leading-none tracking-tight my-6">
            {mask(item.title || item.label)}
          </h2>
          <p className="text-lg opacity-85">{mask(item.description || "")}</p>
        </div>
        {item.quote && (
          <blockquote className="m-0 p-8 md:p-12 bg-linear-to-tr from-card to-primary/20 rounded-xl border border-border">
            <span className="text-primary text-7xl font-serif leading-none">
              “
            </span>
            <p className="font-serif italic text-[clamp(24px,2.6vw,36px)] leading-tight">
              {mask(item.quote)}
            </p>
          </blockquote>
        )}
      </div>
      <div className="flex justify-between items-center py-5">
        <Button
          variant="ghost"
          disabled={!index}
          onClick={() => go(list[index - 1])}
        >
          ← Previous
        </Button>
        <small>Selected passages</small>
        <Button
          disabled={index === list.length - 1}
          onClick={() => go(list[index + 1])}
        >
          Next →
        </Button>
      </div>
    </div>
  );
}
function Front({ edition: e, mask, go, item }: Props) {
  const [first, ...rest] = mask(e.headline).split(". ");
  return (
    <>
      <div className="flex justify-between mt-7">
        <small>Reader　/　Special edition</small>
        <small>{mask(e.date)}</small>
      </div>
      <h1 className="font-serif text-center text-[clamp(44px,10vw,134px)] font-bold leading-none tracking-[-.065em] border-t border-foreground pt-2 pb-4 mt-2">
        {mask(e.title)}
      </h1>
      <div className="flex items-center justify-between border-t-4 [border-top-style:double] border-b-2 border-foreground py-2">
        <small>The council record</small>
        <em className="hidden md:block font-serif text-lg">
          {mask(e.intro || "")}
        </em>
        <small>Special edition</small>
      </div>
      <div className="debate-lead grid md:grid-cols-[2.4fr_1fr] gap-7 py-7 border-b-4 [border-bottom-style:double] border-foreground">
        <div>
          <small>The ruling　/　Final</small>
          <h2 className="font-serif text-[clamp(36px,4.3vw,62px)] leading-none tracking-tight my-4 font-bold">
            {first}
            {rest.length > 0 && (
              <>
                .<br />
                <em className="font-normal">{rest.join(". ")}</em>
              </>
            )}
          </h2>
          <div className="grid sm:grid-cols-2 gap-4 items-center">
            <p className="font-serif text-lg leading-snug first-letter:float-left first-letter:text-6xl first-letter:mr-2">
              {mask(e.summary)}
            </p>
            <Engraving />
          </div>
        </div>
        <aside className="md:border-l border-border md:pl-7">
          <small>Opinion　/　{mask(item.label)}</small>
          <h3 className="font-serif font-bold text-3xl my-4">
            {mask(item.title || item.label)}
          </h3>
          {item.quote && (
            <p className="font-serif text-2xl italic">{mask(item.quote)}</p>
          )}
          <div className="mt-6 border-t border-border pt-3">
            <small>From the library</small>
            {e.items
              .filter((i) => i.view === "front")
              .map((i) => (
                <Button
                  key={i.label}
                  variant="ghost"
                  className="flex w-full justify-between px-0"
                  aria-pressed={i === item}
                  onClick={() => go(i)}
                >
                  {mask(i.label)} <ArrowRight />
                </Button>
              ))}
          </div>
        </aside>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 py-4 gap-3">
        {e.seats.map(({ id }, n) => {
          const profile = e.items.find(
            (i) => i.view === "profiles" && i.seat === id,
          );
          return (
            profile && (
              <Button
                key={id}
                variant="ghost"
                className="h-auto px-1 whitespace-normal text-left justify-start"
                onClick={() => go(profile)}
              >
                <span
                  className="size-8 rounded-full border shrink-0 grid place-items-center"
                  style={{ color: paper[n % 4] }}
                >
                  {mask(id)}
                </span>
                <span>
                  <small>Seat {mask(id)}</small>
                  <span className="block font-serif text-lg leading-tight">
                    {mask(profile.title || profile.label)}
                  </span>
                </span>
              </Button>
            )
          );
        })}
      </div>
    </>
  );
}
function Engraving() {
  return (
    <svg
      className="debate-engraving block w-full max-w-[460px] place-self-center"
      viewBox="0 0 450 280"
      role="img"
      aria-label="An engraving of two divergent paper records above the same stack of pages"
    >
      <defs>
        <pattern
          id="debate-hatch"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(34)"
        >
          <path d="M0 0V4" stroke="#39352d" strokeWidth="1.5" />
        </pattern>
      </defs>
      <circle cx="229" cy="127" r="108" fill="#a33d25" />
      {Array.from({ length: 39 }, (_, n) => (
        <path
          key={n}
          d={"M5 " + (39 + 5 * n) + "H445"}
          stroke="#fcf6e4"
          opacity=".55"
        />
      ))}
      <path d="M10 213l211-48 213 59-222 50z" fill="url(#debate-hatch)" />
      {[0, 1, 2, 3, 4, 5, 6].map((n) => (
        <path
          key={n}
          d={"M46 " + (205 - n * 5) + "l184 -60 171 56 -182 60z"}
          stroke="#28291f"
          fill={n === 6 ? "#ded6c1" : "#fbf5e6"}
          strokeWidth="2"
        />
      ))}
      <path
        d="M46 175L219 231L401 171L401 203L219 261L46 205Z"
        fill="url(#debate-hatch)"
      />
      {[0, 1].map((n) => (
        <g key={n} transform={n ? "translate(453,0) scale(-1,1)" : ""}>
          <path
            d="M222 223Q179 165 59 179L15 88Q130 61 216 151Z"
            fill="#fcf6e8"
            stroke="#292821"
            strokeWidth="2.7"
          />
          {Array.from({ length: 18 }, (_, i) => (
            <path
              key={i}
              d={
                "M" +
                (27 + i * 2) +
                " " +
                (96 + 4 * i) +
                "Q140 " +
                (65 + i * 4.8) +
                " 211 " +
                (154 + i * 3.3)
              }
              fill="none"
              stroke="#34352f"
              strokeWidth={i < 3 ? 2.9 : 1.2}
            />
          ))}
          <path
            d="M221 213Q174 139 79 141L77 37Q162 44 199 117Z"
            fill="#fcf6e8"
            stroke="#22231c"
            strokeWidth="2.3"
          />
          {Array.from({ length: 16 }, (_, i) => (
            <path
              key={i}
              d={
                "M86 " +
                (50 + 5.3 * i) +
                " Q150 " +
                (53 + 5 * i) +
                " " +
                (189 + i) +
                " " +
                (119 + i * 4.5)
              }
              fill="none"
              stroke="#33342e"
              strokeWidth={i === 1 ? 4 : 1.45}
            />
          ))}
        </g>
      ))}
      <path
        d="M223 220V93M205 113l18-20 18 20"
        stroke="#fdf4dd"
        fill="none"
        strokeWidth="3"
      />
    </svg>
  );
}
