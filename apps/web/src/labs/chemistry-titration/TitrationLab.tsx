import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { LabLayout } from '../../lab-shell/LabLayout';
import { setSandboxGraphDataset } from '../../lib/sandboxDemoBridge';

type TapSetting = 'closed' | 'dropwise' | 'slow' | 'fast';

interface TitreRow {
  id: number;
  label: string;
  initial: number;
  final: number;
  titre: number;
  concordant?: boolean;
}

const INITIAL_TITRATIONS: TitreRow[] = [];

export function TitrationLab() {
  const navigate = useNavigate();
  const [initialReading, setInitialReading] = useState(0.4);
  const [buretteReading, setBuretteReading] = useState(19.0);
  const [tapSetting, setTapSetting] = useState<TapSetting>('closed');
  const [indicator, setIndicator] = useState<'Phenolphthalein' | 'Methyl orange'>('Phenolphthalein');
  const [swirled, setSwirled] = useState(true);
  const [titrations, setTitrations] = useState<TitreRow[]>(INITIAL_TITRATIONS);
  const [logMsg, setLogMsg] = useState(
    'log > Flask prepared: 25.0 cm³ of B (NaOH) + 2 drops phenolphthalein.'
  );

  // Vix Live Tutorial Sandbox Mode (analogous 18.50 cm³ methyl-orange acid so student's graded 24.20 cm³ acid stays untouched)
  const [tutorialSandbox, setTutorialSandbox] = useState<{
    title: string;
    note: string;
  } | null>(null);
  const [demoTitrations, setDemoTitrations] = useState<TitreRow[]>([]);
  const savedRealRef = useRef<{
    initialReading: number;
    buretteReading: number;
    indicator: 'Phenolphthalein' | 'Methyl orange';
    swirled: boolean;
  } | null>(null);
  const demoTimersRef = useRef<number[]>([]);

  const clearDemoTimers = () => {
    for (const id of demoTimersRef.current) window.clearTimeout(id);
    demoTimersRef.current = [];
  };
  useEffect(() => () => clearDemoTimers(), []);

  const lastTickRef = useRef<number>(0);

  // Graded equivalence = 24.20 cm³; analogous Tutorial Sandbox equivalence = 18.50 cm³
  const equivalenceTitre = tutorialSandbox ? 18.5 : 24.2;
  const activeTitrations = tutorialSandbox ? demoTitrations : titrations;
  const volumeDelivered = Math.max(0, buretteReading - initialReading);

  const flowRates: Record<TapSetting, number> = {
    closed: 0,
    dropwise: 0.08,
    slow: 0.45,
    fast: 1.6,
  };

  const calculatePH = (volAdded: number): number => {
    const diff = equivalenceTitre - volAdded;
    if (diff > 0.05) {
      return Math.min(13.0, Math.max(8.3, 11.2 + Math.log10(diff / 10)));
    }
    if (Math.abs(diff) <= 0.05) {
      return 7.0;
    }
    return Math.max(1.4, 3.2 - Math.log10(-diff + 0.1));
  };

  const pH = calculatePH(volumeDelivered);

  useEffect(() => {
    if (tapSetting === 'closed' || buretteReading >= 50) {
      lastTickRef.current = 0;
      return;
    }

    let frameId: number;
    const step = (now: number) => {
      if (!lastTickRef.current) lastTickRef.current = now;
      const dt = (now - lastTickRef.current) / 1000;
      lastTickRef.current = now;

      setBuretteReading((prev) => {
        const next = Math.min(50.0, prev + flowRates[tapSetting] * dt);
        return next;
      });
      if (dt > 0) setSwirled(false);

      frameId = requestAnimationFrame(step);
    };

    frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, [tapSetting, buretteReading]);

  const handleSetTap = (nextTap: TapSetting) => {
    setTapSetting(nextTap);
    setLogMsg(
      nextTap === 'closed'
        ? `log > Tap closed at ${buretteReading.toFixed(2)} cm³.`
        : `log > Tap set to ${nextTap} (${flowRates[nextTap]} cm³ s⁻¹).`
    );
  };

  const handleSwirl = () => {
    setSwirled(true);
    setLogMsg('log > Conical flask swirled — indicator colour uniform.');
  };

  const handleRefillAndNewFlask = () => {
    setTapSetting('closed');
    setInitialReading(0.0);
    setBuretteReading(0.0);
    setSwirled(true);
    setLogMsg(
      `log > Burette refilled to 0.00 cm³. Fresh 25.0 cm³ of B pipetted into clean flask.`
    );
  };

  const handleRecordFinal = () => {
    setTapSetting('closed');
    const roundedFinal = Math.round(buretteReading * 20) / 20;
    const titre = Number((roundedFinal - initialReading).toFixed(2));
    const idx = activeTitrations.length;
    const label = idx === 0 ? 'Rough' : idx === 1 ? '1st' : idx === 2 ? '2nd' : `${idx}th`;
    const isConcordant = activeTitrations.some(
      (t) => t.label !== 'Rough' && Math.abs(t.titre - titre) <= 0.1
    );

    const newRow: TitreRow = {
      id: activeTitrations.length + 1,
      label,
      initial: initialReading,
      final: roundedFinal,
      titre,
      concordant: isConcordant,
    };

    if (tutorialSandbox) {
      setDemoTitrations((prev) => [...prev, newRow]);
    } else {
      setTitrations((prev) => [...prev, newRow]);
    }
    setLogMsg(
      `log > ${tutorialSandbox ? '[Vix Demo] ' : ''}Recorded ${label} titration: initial ${initialReading.toFixed(2)} cm³, final ${roundedFinal.toFixed(2)} cm³, titre ${titre.toFixed(2)} cm³.`
    );
  };

  const exitTitrationSandbox = () => {
    clearDemoTimers();
    setSandboxGraphDataset(null);
    const saved = savedRealRef.current;
    savedRealRef.current = null;
    setTutorialSandbox(null);
    setDemoTitrations([]);
    setTapSetting('closed');
    if (saved) {
      setInitialReading(saved.initialReading);
      setBuretteReading(saved.buretteReading);
      setIndicator(saved.indicator);
      setSwirled(saved.swirled);
    }
    setLogMsg('log > Exited Titration Tutorial Sandbox and restored your real burette & table.');
  };

  // Vix Live Tutorial Sandbox listener for Chemistry Titration (step-by-step Rough -> 1st Accurate -> 2nd Concordant)
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onBenchControl = (ev: Event) => {
      const detail = (ev as CustomEvent<{ action: string; params?: Record<string, unknown> }>).detail;
      if (!detail?.action) return;
      const { action, params = {} } = detail;

      const ensureSandbox = () => {
        if (!savedRealRef.current) {
          savedRealRef.current = { initialReading, buretteReading, indicator, swirled };
        }
        setTutorialSandbox({
          title: String(
            params.scenarioTitle || 'Tutorial Demo: Analogous Acid Titration (Methyl Orange · Ve = 18.50 cm³)'
          ),
          note: String(
            params.analogNote ||
              'Uses a separate 18.50 cm³ demo acid so your graded acid A concentration stays hidden.'
          ),
        });
      };

      if (action === 'end_tutorial_sandbox') {
        exitTitrationSandbox();
        return;
      }

      if (action === 'start_tutorial_sandbox' || (action === 'run_demo_step' && String(params.step || 'setup') === 'setup')) {
        clearDemoTimers();
        ensureSandbox();
        setDemoTitrations([]);
        setSandboxGraphDataset(null);
        setTapSetting('closed');
        setIndicator('Methyl orange');
        setInitialReading(0.0);
        setBuretteReading(0.0);
        setSwirled(true);
        setLogMsg(
          'log > [Vix Demo · Step 1 Setup] Rinsed & filled burette to 0.00 cm³, pipetted 25.0 cm³ NaOH, added 2 drops Methyl orange (yellow in base).'
        );
        return;
      }

      if (action === 'run_demo_step') {
        const step = String(params.step || 'trial_1');
        clearDemoTimers();
        ensureSandbox();
        setIndicator('Methyl orange');

        const trialSpecs: Record<string, { id: number; label: string; finalVol: number; concordant: boolean }> = {
          trial_1: { id: 1, label: 'Rough', finalVol: 18.9, concordant: false },
          trial_2: { id: 2, label: '1st', finalVol: 18.5, concordant: false },
          trial_3: { id: 3, label: '2nd', finalVol: 18.55, concordant: true },
          trial_4: { id: 4, label: '3rd', finalVol: 18.5, concordant: true },
        };
        const spec = trialSpecs[step];
        if (spec) {
          setTapSetting('closed');
          setInitialReading(0.0);
          setBuretteReading(0.0);
          setSwirled(true);

          // Smooth visible delivery animation: fast to near endpoint, dropwise to exact endpoint, swirl & record!
          const t1 = window.setTimeout(() => {
            setBuretteReading(Math.max(0, spec.finalVol - 2.0));
            setSwirled(false);
            setLogMsg(`log > [Vix Demo] Running acid steadily near endpoint (${(spec.finalVol - 2.0).toFixed(2)} cm³)...`);
          }, 260);
          const t2 = window.setTimeout(() => {
            setBuretteReading(spec.finalVol);
            setSwirled(true);
            const row: TitreRow = {
              id: spec.id,
              label: spec.label,
              initial: 0.0,
              final: spec.finalVol,
              titre: spec.finalVol,
              concordant: spec.concordant,
            };
            setDemoTitrations((prev) => {
              const updated = [...prev.filter((r) => r.label !== spec.label), row];
              if (updated.length >= 2) {
                setSandboxGraphDataset({
                  lab: 'chemistry',
                  returnRoute: '/lab/chemistry/titration',
                  returnLabel: 'Titration Lab',
                  title: 'Acid–Base Titration Curve (Analogous Demo Acid · Ve = 18.50 cm³)',
                  subtitle: 'pH vs Volume of Acid Added (Concordant mean = 18.53 cm³)',
                  xLabel: 'Volume of Acid Added',
                  yLabel: 'Flask pH',
                  xUnit: 'cm³',
                  yUnit: 'pH',
                  extraColHeader: 'Colour',
                  xMax: 30.0,
                  yMax: 14.0,
                  formulaNote: 'C_A · V_A = C_B · V_B → C_A = (0.100 × 25.0) / 18.53',
                  derivedConstantLabel: 'Demo Acid Concentration C_A',
                  derivedConstantValue: '0.135 mol dm⁻³',
                  points: [
                    { sn: 1, x: 0.0, y: 12.8, xFormatted: '0.00', yFormatted: '12.8', extraCol: 'Yellow (base)' },
                    { sn: 2, x: 15.0, y: 11.4, xFormatted: '15.00', yFormatted: '11.4', extraCol: 'Yellow' },
                    { sn: 3, x: 18.5, y: 7.0, xFormatted: '18.50', yFormatted: '7.0', extraCol: 'Orange endpoint' },
                    { sn: 4, x: 22.0, y: 2.1, xFormatted: '22.00', yFormatted: '2.1', extraCol: 'Red (excess acid)' },
                  ],
                });
              }
              return updated;
            });
            setLogMsg(
              `log > [Vix Demo · ${spec.label}] Swirled flask → sharp endpoint at ${spec.finalVol.toFixed(2)} cm³${spec.concordant ? ' (CONCORDANT ≤ 0.10 cm³ ✓)' : ''}.`
            );
          }, 780);
          demoTimersRef.current = [t1, t2];
        }
      } else if (action === 'set_tap' && typeof params.tap === 'string') {
        handleSetTap(params.tap as TapSetting);
      } else if (action === 'swirl_flask') {
        handleSwirl();
      } else if (action === 'refill_burette') {
        handleRefillAndNewFlask();
      } else if (action === 'record_demo_trial') {
        handleRecordFinal();
      }
    };

    window.addEventListener('vix:bench-control', onBenchControl);
    return () => window.removeEventListener('vix:bench-control', onBenchControl);
  });

  // Liquid height inside burette (0 cm³ is at y=30, 50 cm³ is at y=330)
  const liquidTopY = 30 + (buretteReading / 50) * 300;
  const liquidHeight = Math.max(0, 336 - liquidTopY);

  // Solution colour in flask
  const getSolutionFill = () => {
    if (indicator === 'Phenolphthalein') {
      if (pH >= 8.4) return 'rgba(236, 72, 153, 0.80)';
      if (pH >= 7.8) return 'rgba(244, 114, 182, 0.42)';
      return 'rgba(203, 213, 225, 0.18)';
    } else {
      if (pH >= 4.4) return 'rgba(250, 204, 21, 0.72)';
      if (pH >= 3.2) return 'rgba(251, 146, 60, 0.75)';
      return 'rgba(239, 68, 68, 0.75)';
    }
  };

  // Dot on pH curve (V(acid) 0..40 maps to x 35..235, pH 1..14 maps to y 112..25)
  const curveDotX = 35 + (Math.min(volumeDelivered, 40) / 40) * 200;
  const curveDotY = 112 - ((pH - 1) / 13) * 87;

  return (
    <LabLayout
      experimentTitle="Acid–base titration: HCl vs NaOH"
      subtitle="Graded · find the concentration of acid A · autosaved"
      activeLab="chemistry"
      mode="graded"
      headerRightExtra={
        <span className="hidden sm:inline-block px-3 py-1 rounded-full bg-[#121A2B] border border-[#22304A] text-xs text-[#C9D3E6]">
          Lab coat ✓ · Goggles ✓
        </span>
      }
      nextStepLabel="Calculate →"
      onNextStep={() => navigate('/attempt/demo/results')}
      toolRail={[
        { id: 'pointer', label: 'Interact', icon: 'pointer', active: true },
        { id: 'flask', label: 'Glassware', icon: 'flask' },
        { id: 'zoom', label: 'Meniscus magnifier', icon: 'zoom' },
        { id: 'alert', label: 'Hazard sheet', icon: 'alert' },
        { id: 'note', label: 'Lab notebook', icon: 'note' },
      ]}
      toolRailAccent="bg-[#3A2112] text-[#FDBA74]"
      leftTray={
        <div className="space-y-4">
          <div>
            <div className="text-[11px] font-bold tracking-wider uppercase text-[#93A0B8] mb-2.5">
              APPARATUS
            </div>
            <div className="space-y-2">
              {[
                { name: 'Burette, 50 cm³', sub: '± 0.05 cm³ · rinsed with acid A' },
                { name: 'Pipette, 25.0 cm³', sub: 'rinsed with base B' },
                { name: 'Conical flask, 250 cm³', sub: 'rinsed with distilled water' },
                { name: 'White tile · retort stand', sub: 'on bench' },
              ].map((item) => (
                <div
                  key={item.name}
                  className="bg-[#121A2B] border border-[#22304A] rounded-xl px-3 py-2.5"
                >
                  <div className="text-xs font-semibold text-[#E6EBF5]">{item.name}</div>
                  <div className="text-[11px] text-[#93A0B8] leading-snug mt-0.5">{item.sub}</div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-bold tracking-wider uppercase text-[#93A0B8] mb-2">
              REAGENTS
            </div>
            <div className="space-y-2">
              <div className="bg-[#121A2B] border border-[#22304A] rounded-xl px-3 py-2.5">
                <div className="text-xs font-semibold text-[#E6EBF5]">A · HCl (aq)</div>
                <div className="text-[11px] text-[#93A0B8]">concentration unknown</div>
              </div>
              <div className="bg-[#121A2B] border border-[#22304A] rounded-xl px-3 py-2.5">
                <div className="text-xs font-semibold text-[#E6EBF5]">B · NaOH (aq)</div>
                <div className="text-[11px] text-[#93A0B8]">0.100 mol dm⁻³</div>
              </div>
            </div>
          </div>

          <div>
            <label
              htmlFor="indicator-select"
              className="block text-[11px] text-[#93A0B8] mb-1.5"
            >
              Indicator (2 drops)
            </label>
            <select
              id="indicator-select"
              value={indicator}
              onChange={(e) =>
                setIndicator(e.target.value as 'Phenolphthalein' | 'Methyl orange')
              }
              className="w-full bg-[#121A2B] border border-[#22304A] rounded-xl px-3 py-2 text-xs text-[#E6EBF5] focus:outline-none focus:border-[#F97316]"
            >
              <option value="Phenolphthalein">Phenolphthalein</option>
              <option value="Methyl orange">Methyl orange</option>
            </select>
          </div>
        </div>
      }
      bottomDock={
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-stretch">
          {/* Burette tap controls */}
          <div className="md:col-span-6 bg-[#121A2B] border border-[#22304A] rounded-xl p-3.5 flex flex-col justify-between space-y-2.5">
            <div className="text-xs text-[#93A0B8]">Burette tap</div>
            <div className="grid grid-cols-4 gap-2">
              {(['closed', 'dropwise', 'slow', 'fast'] as TapSetting[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => handleSetTap(mode)}
                  className={`py-2 rounded-lg text-xs font-semibold capitalize transition-colors cursor-pointer ${
                    tapSetting === mode
                      ? 'bg-[#F97316] text-[#0B1220]'
                      : 'bg-[#0B1220] hover:bg-[#192338] border border-[#22304A] text-[#E6EBF5]'
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={handleSwirl}
                className="py-2 px-2.5 rounded-lg bg-[#0B1220] hover:bg-[#192338] border border-[#22304A] text-xs font-semibold text-[#E6EBF5] transition-colors cursor-pointer"
              >
                Swirl flask
              </button>
              <button
                type="button"
                onClick={handleRefillAndNewFlask}
                className="py-2 px-2.5 rounded-lg bg-[#0B1220] hover:bg-[#192338] border border-[#22304A] text-xs font-semibold text-[#E6EBF5] transition-colors cursor-pointer leading-tight"
              >
                Refill &amp; new flask
              </button>
              <button
                type="button"
                onClick={handleRecordFinal}
                className="py-2 px-2.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-xs font-semibold text-white transition-colors cursor-pointer"
              >
                Record final
              </button>
            </div>
          </div>

          {/* Burette reading */}
          <div className="md:col-span-3 bg-[#121A2B] border border-[#22304A] rounded-xl p-3.5 flex flex-col justify-between">
            <div className="text-xs text-[#93A0B8]">Burette reading</div>
            <div className="font-mono text-3xl font-semibold text-[#FDBA74] my-1">
              {buretteReading.toFixed(2)}
            </div>
            <div className="text-xs font-mono text-[#93A0B8]">
              cm³ · initial {initialReading.toFixed(2)}
            </div>
          </div>

          {/* pH probe */}
          <div className="md:col-span-3 bg-[#121A2B] border border-[#22304A] rounded-xl p-3.5 flex flex-col justify-between">
            <div className="text-xs text-[#93A0B8]">pH probe (practice only)</div>
            <div className="font-mono text-3xl font-semibold text-[#E6EBF5] my-1">
              {pH.toFixed(2)}
            </div>
            <div className="text-xs font-mono text-[#93A0B8]">25.0 °C</div>
          </div>
        </div>
      }
      logMessage={logMsg}
      rightPanel={
        <div className="space-y-3.5">
          <div>
            <h2 className="font-display text-sm font-bold text-[#E6EBF5] mb-2">
              {tutorialSandbox ? 'Demo Titration table' : 'Titration table'}
            </h2>
            <div className="bg-[#121A2B] border border-[#22304A] rounded-xl overflow-hidden">
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="border-b border-[#1E2A42] text-[#93A0B8] text-[11px]">
                    <th className="py-2 px-2.5 text-left">Burette / cm³</th>
                    <th className="py-2 px-2 text-right">Initial</th>
                    <th className="py-2 px-2 text-right">Final</th>
                    <th className="py-2 px-2.5 text-right">Titre</th>
                  </tr>
                </thead>
                <tbody>
                  {activeTitrations.map((row) => (
                    <tr
                      key={row.id}
                      className="border-b border-[#1E2A42]/60 last:border-b-0 text-[#E6EBF5]"
                    >
                      <td className="py-1.5 px-2.5 font-sans font-medium">{row.label}</td>
                      <td className="py-1.5 px-2 text-right">{row.initial.toFixed(2)}</td>
                      <td className="py-1.5 px-2 text-right">{row.final.toFixed(2)}</td>
                      <td className="py-1.5 px-2.5 text-right text-[#FDBA74] font-semibold">
                        {row.titre.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="bg-[#121A2B] border border-[#22304A] rounded-xl p-3 text-xs text-[#C9D3E6] leading-relaxed">
            Record at least two accurate titres within 0.10 cm³ of each other.
          </div>

          {/* pH curve */}
          <div className="bg-[#121A2B] border border-[#22304A] rounded-xl p-3.5">
            <div className="text-xs text-[#93A0B8] mb-2">pH curve · this flask</div>
            <svg viewBox="0 0 260 145" className="w-full h-auto">
              <line x1="35" y1="15" x2="35" y2="115" stroke="#3A4A68" strokeWidth="1" />
              <line x1="35" y1="115" x2="240" y2="115" stroke="#3A4A68" strokeWidth="1" />
              <line
                x1="35"
                y1="68"
                x2="240"
                y2="68"
                stroke="#3A4A68"
                strokeWidth="1"
                strokeDasharray="3 3"
              />
              <text
                x="138"
                y="135"
                fill="#93A0B8"
                fontSize="8"
                fontFamily="JetBrains Mono, monospace"
                textAnchor="middle"
              >
                V(acid) / cm³ (0 – 40)
              </text>
              <text
                x="12"
                y="68"
                fill="#93A0B8"
                fontSize="8"
                fontFamily="JetBrains Mono, monospace"
                textAnchor="middle"
                transform="rotate(-90 12 68)"
              >
                pH
              </text>
              {/* Sigmoidal titration curve */}
              <path
                d="M 35 24 Q 130 28 153 38 C 156 42, 156 96, 160 100 Q 185 108 238 110"
                fill="none"
                stroke="#FDBA74"
                strokeWidth="1.75"
              />
              {/* Current volume marker */}
              <circle cx={curveDotX} cy={curveDotY} r="3.5" fill="#FFFFFF" />
            </svg>
          </div>

          {/* Lab Assistant */}
          <div className="bg-[#121A2B] border border-[#22304A] rounded-xl p-3.5">
            <div className="text-[11px] font-bold tracking-wider uppercase text-[#60A5FA] mb-1.5">
              LAB ASSISTANT
            </div>
            <p className="text-xs text-[#C9D3E6] leading-relaxed">
              Near the end point, the pink fades more slowly after each drop. What should you
              change about how fast you add acid?
            </p>
          </div>
        </div>
      }
    >
      {/* Vix Live Tutorial Sandbox Banner */}
      {tutorialSandbox && (
        <div className="mb-2 px-4 py-2.5 rounded-xl bg-[#0F2942] border border-[#38BDF8] flex flex-wrap items-center justify-between gap-2 text-xs z-20">
          <div>
            <span className="font-mono font-bold text-[#38BDF8] mr-2">
              VIX LIVE TUTORIAL SANDBOX
            </span>
            <span className="text-white font-semibold">{tutorialSandbox.title}</span>
            <span className="text-[#93C5FD] ml-2">({tutorialSandbox.note})</span>
          </div>
          <button
            type="button"
            onClick={exitTitrationSandbox}
            className="px-3 py-1 rounded-lg bg-[#38BDF8] hover:bg-[#0EA5E9] text-[#0B1220] font-bold text-[11px] cursor-pointer shrink-0"
          >
            Exit Demo &amp; Restore My Bench
          </button>
        </div>
      )}

      {/* Top Status Pill on Bench */}
      <div className="flex items-center justify-between z-10">
        <div className="px-3 py-1 rounded-full bg-[#121A2B]/90 border border-[#22304A] text-xs text-[#E6EBF5]">
          Titration #{activeTitrations.length + 1} · tap {tapSetting}
        </div>
        {!swirled && (
          <div className="px-3 py-1 rounded-full bg-[#3A2112] border border-[#F97316] text-xs text-[#FDBA74]">
            Local colour streak — swirl flask
          </div>
        )}
      </div>

      {/* Main Burette + Conical Flask + Meniscus ×8 SVG matching D2-chemistry-titration-bench.svg */}
      <div className="flex-1 flex items-center justify-center my-1">
        <svg
          viewBox="0 0 600 460"
          className="w-full max-w-[660px] h-auto max-h-[430px]"
          role="img"
          aria-label={`Burette above a conical flask on a white tile; burette reads ${buretteReading.toFixed(2)} cubic centimetres`}
        >
          {/* Bench surface */}
          <rect x="60" y="440" width="480" height="12" rx="3" fill="#22304A" />
          {/* Retort stand base */}
          <rect x="170" y="428" width="90" height="14" rx="3" fill="#3A4A68" />
          {/* Retort stand vertical rod */}
          <rect x="206" y="20" width="10" height="410" fill="#3A4A68" />
          {/* Boss & clamp */}
          <rect x="212" y="120" width="80" height="10" rx="3" fill="#55688C" />
          <rect x="280" y="112" width="24" height="26" rx="4" fill="#8A6A4A" />

          {/* Burette glass column */}
          <rect
            x="289"
            y="26"
            width="22"
            height="312"
            rx="4"
            fill="#C9D3E6"
            opacity="0.12"
            stroke="#93A0B8"
            strokeWidth="1"
          />

          {/* Acid liquid column inside burette */}
          <rect
            x="291"
            y={liquidTopY}
            width="18"
            height={liquidHeight}
            fill="#93C5FD"
            opacity="0.35"
          />

          {/* Curved meniscus line at top of liquid column */}
          <path
            d={`M 291 ${liquidTopY} Q 300 ${liquidTopY + 4} 309 ${liquidTopY}`}
            fill="none"
            stroke="#BFDBFE"
            strokeWidth="1.5"
          />

          {/* Burette scale graduations 0..50 */}
          {[0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50].map((mark) => {
            const y = 30 + (mark / 50) * 300;
            const isLabelled = mark % 10 === 0;
            return (
              <g key={mark}>
                <line
                  x1="311"
                  y1={y}
                  x2={isLabelled ? 320 : 316}
                  y2={y}
                  stroke="#93A0B8"
                  strokeWidth="1"
                />
                {isLabelled && (
                  <text
                    x="324"
                    y={y + 3}
                    fill="#93A0B8"
                    fontSize="9"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {mark}
                  </text>
                )}
              </g>
            );
          })}

          {/* Stopcock & jet tip */}
          <rect x="296" y="338" width="8" height="18" fill="#C9D3E6" opacity="0.3" />
          <rect x="287" y="342" width="26" height="8" rx="3" fill="#F97316" />
          <path d="M298 356 L302 356 L301 372 L299 372 Z" fill="#C9D3E6" opacity="0.4" />

          {/* Falling drops when tap is open */}
          {tapSetting !== 'closed' && (
            <>
              <circle cx="300" cy="382" r="2.5" fill="#93C5FD" />
              <circle cx="300" cy="396" r="2.2" fill="#93C5FD" opacity="0.75" />
            </>
          )}

          {/* Conical Flask outline */}
          <path
            d="M286 372 L314 372 L314 392 L352 428 Q356 436 346 438 L254 438 Q244 436 248 428 L286 392 Z"
            fill="#C9D3E6"
            opacity="0.10"
            stroke="#93A0B8"
            strokeWidth="1.2"
          />

          {/* Solution inside Conical Flask */}
          <path
            d="M273 404 L327 404 L350 430 Q352 436 346 437 L254 437 Q248 436 250 430 Z"
            fill={getSolutionFill()}
          />

          {/* White porcelain tile under flask */}
          <rect x="232" y="438" width="136" height="4" fill="#F1F5F9" />

          {/* Magnified Meniscus ×8 Circle Inset */}
          <g transform="translate(470 150)">
            <circle cx="0" cy="0" r="62" fill="#0B1220" stroke="#F97316" strokeWidth="2" />
            {[-32, -24, -16, -8, 0, 8, 16, 24, 32].map((dy) => (
              <line
                key={dy}
                x1="-20"
                y1={dy}
                x2={dy === 0 ? 10 : 2}
                y2={dy}
                stroke="#93A0B8"
                strokeWidth="1"
              />
            ))}
            <text
              x="16"
              y="3"
              fill="#C9D3E6"
              fontSize="9"
              fontFamily="JetBrains Mono, monospace"
            >
              {buretteReading.toFixed(1)}
            </text>
            <path d="M-40 -4 Q-20 10 0 -4" fill="none" stroke="#93C5FD" strokeWidth="2" />
            <line
              x1="-48"
              y1="3"
              x2="12"
              y2="3"
              stroke="#F97316"
              strokeWidth="1"
              strokeDasharray="3 2"
            />
            <text
              x="0"
              y="78"
              fill="#FDBA74"
              fontSize="11"
              textAnchor="middle"
              fontFamily="JetBrains Mono, monospace"
            >
              meniscus ×8
            </text>
          </g>
        </svg>
      </div>
    </LabLayout>
  );
}
