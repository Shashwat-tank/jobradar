// Categorical slots stepped for the dark surface (validated palette, fixed order).
export const SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];

// Each skill category owns one slot, so a category keeps its color on every chart.
export const CATEGORY_COLORS: Record<string, string> = {
  language: SERIES[0],
  frontend: SERIES[1],
  backend: SERIES[2],
  database: SERIES[3],
  cloud: SERIES[4],
  devops: SERIES[5],
  data: SERIES[6],
  ml: SERIES[7],
  practice: "#8a8a8a",
};
export const categoryColor = (c: string) => CATEGORY_COLORS[c] ?? "#8a8a8a";
