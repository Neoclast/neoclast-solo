import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import { Props, ShortVertical } from "./ShortVertical";

// Les props viennent de videos/<slug>/props.json, écrit par `solo video rendu` : le manifest validé, plus les
// dimensions du format et les couleurs (config/video.yml). La durée est la somme des scènes.
const exemple: Props = {
  titre: "Exemple",
  fps: 30,
  largeur: 1080,
  hauteur: 1920,
  couleurs: { fond: "#111111", texte: "#FFFFFF", accent: "#F2B705" },
  scenes: [
    { role: "accroche", duree: 2.5, texte: "Une phrase qui arrête le pouce." },
    { role: "appel", duree: 3, texte: "Et toi ?" },
  ],
  voix: null,
  mots: [],
};

const metadata: CalculateMetadataFunction<Props> = ({ props }) => ({
  fps: props.fps,
  width: props.largeur,
  height: props.hauteur,
  // la somme des scènes arrondies une à une, comme ShortVertical les place : ni scène tronquée, ni fin vide
  durationInFrames: Math.max(1, props.scenes.reduce((s, x) => s + Math.max(1, Math.round(x.duree * props.fps)), 0)),
});

export const RemotionRoot: React.FC = () => (
  <Composition
    id="ShortVertical"
    component={ShortVertical}
    defaultProps={exemple}
    calculateMetadata={metadata}
    durationInFrames={1}
    fps={30}
    width={1080}
    height={1920}
  />
);
