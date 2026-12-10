import React from "react";
import { AbsoluteFill, Html5Audio, Img, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export type Scene = {
  role: "accroche" | "corps" | "appel";
  duree: number;
  texte: string;
  visuel?: { prompt: string; fichier?: string }; // une image générée (niveau autonome), dans le dossier de la vidéo
};
export type Mot = { texte: string; debut: number; fin: number };
export type Props = {
  titre: string;
  fps: number;
  largeur: number;
  hauteur: number;
  couleurs: { fond: string; texte: string; accent: string };
  scenes: Scene[];
  voix?: string | null; // un fichier du dossier de la vidéo (rendu avec --public-dir), posé par `video voix`
  mots?: Mot[]; // les mots horodatés, quand le fournisseur de voix les donne : les sous-titres
};

// Les sous-titres mot à mot : une fenêtre de mots autour de celui qu'on entend, ce dernier en couleur d'accent.
const SousTitres: React.FC<{ mots: Mot[]; couleurs: Props["couleurs"] }> = ({ mots, couleurs }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  const i = mots.findIndex((m) => t >= m.debut && t < m.fin);
  const courant = i >= 0 ? i : mots.findIndex((m) => m.debut > t) - 1;
  if (courant < 0) return null;
  const debut = Math.floor(courant / 4) * 4;
  return (
    <div
      style={{
        position: "absolute",
        bottom: height * 0.12,
        left: width * 0.06,
        right: width * 0.06,
        textAlign: "center",
        fontFamily: "Helvetica, Arial, sans-serif",
        fontWeight: 700,
        fontSize: width * 0.05,
        color: couleurs.texte,
      }}
    >
      {mots.slice(debut, debut + 4).map((m, k) => (
        <span key={k} style={{ color: debut + k === i ? couleurs.accent : couleurs.texte }}>
          {m.texte}{" "}
        </span>
      ))}
    </div>
  );
};

// Une scène : le texte entre en glissant, l'accroche est plus grande, l'appel porte la couleur d'accent.
const Carton: React.FC<{ scene: Scene; couleurs: Props["couleurs"]; frames: number }> = ({ scene, couleurs, frames }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const entree = spring({ frame, fps, config: { damping: 200 } });
  const sortie = interpolate(frame, [frames - 6, frames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const taille = (scene.role === "accroche" ? 0.085 : 0.07) * width;
  const zoom = interpolate(frame, [0, frames], [1, 1.08]);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: width * 0.08 }}>
      {scene.visuel?.fichier ? (
        <AbsoluteFill>
          <Img src={staticFile(scene.visuel.fichier)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }} />
          <AbsoluteFill style={{ backgroundColor: couleurs.fond, opacity: 0.55 }} />
        </AbsoluteFill>
      ) : null}
      <div
        style={{
          color: scene.role === "appel" ? couleurs.accent : couleurs.texte,
          fontFamily: "Helvetica, Arial, sans-serif",
          fontWeight: 800,
          fontSize: taille,
          lineHeight: 1.15,
          textAlign: "center",
          opacity: entree * sortie,
          transform: `translateY(${(1 - entree) * 60}px)`,
        }}
      >
        {scene.texte}
      </div>
    </AbsoluteFill>
  );
};

export const ShortVertical: React.FC<Props> = ({ scenes, couleurs, voix, mots }) => {
  const { fps, width, durationInFrames } = useVideoConfig();
  const frame = useCurrentFrame();
  let debut = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: couleurs.fond }}>
      {voix ? <Html5Audio src={staticFile(voix)} /> : null}
      {scenes.map((s, i) => {
        const frames = Math.max(1, Math.round(s.duree * fps));
        const from = debut;
        debut += frames;
        return (
          <Sequence key={i} from={from} durationInFrames={frames}>
            <Carton scene={s} couleurs={couleurs} frames={frames} />
          </Sequence>
        );
      })}
      {mots && mots.length ? <SousTitres mots={mots} couleurs={couleurs} /> : null}
      <div
        style={{
          position: "absolute",
          left: 0,
          bottom: 0,
          height: width * 0.012,
          width: `${(frame / durationInFrames) * 100}%`,
          backgroundColor: couleurs.accent,
        }}
      />
    </AbsoluteFill>
  );
};
