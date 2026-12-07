export default interface CrsInfo {
  /** False when PROJ doesn't recognise the text; the other fields are then empty. */
  known: boolean;
  name: string | null;
  /** Unit names of the axes, without repeats, such as ["degree", "metre"]. */
  units: string[];
  area_of_use: string | null;
}
