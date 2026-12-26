import type {Check} from "../lib/check";

export function Evidence({result}:{result:Check}){
  const {output,match}=result;
  if (!match) return output;
  const start=output.indexOf(match);
  return <>{output.slice(0,start)}<mark>{match}</mark>{output.slice(start+match.length)}</>;
}
