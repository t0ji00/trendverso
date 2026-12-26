//! Comparación de secuencias con el mismo algoritmo que difflib de Python (mismos umbrales, mismos resultados).
use std::collections::HashMap;
use std::hash::Hash;

pub struct Dif<'a, T> {
    a: &'a [T],
    b: &'a [T],
    b2j: HashMap<&'a T, Vec<usize>>,
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Op {
    Igual,
    Cambia,
    Quita,
    Pone,
}

impl<'a, T: Eq + Hash> Dif<'a, T> {
    pub fn new(a: &'a [T], b: &'a [T], autojunk: bool) -> Self {
        let mut b2j: HashMap<&T, Vec<usize>> = HashMap::new();
        for (i, x) in b.iter().enumerate() {
            b2j.entry(x).or_default().push(i);
        }
        if autojunk && b.len() >= 200 {
            let tope = b.len() / 100 + 1;
            b2j.retain(|_, v| v.len() <= tope);
        }
        Dif { a, b, b2j }
    }

    fn largo(&self, alo: usize, ahi: usize, blo: usize, bhi: usize) -> (usize, usize, usize) {
        let (mut bi, mut bj, mut bs) = (alo, blo, 0);
        let mut j2: HashMap<usize, usize> = HashMap::new();
        for i in alo..ahi {
            let mut n = HashMap::new();
            for &j in self.b2j.get(&self.a[i]).map_or(&[][..], |v| v) {
                if j < blo {
                    continue;
                }
                if j >= bhi {
                    break;
                }
                let k = j.checked_sub(1).and_then(|x| j2.get(&x)).copied().unwrap_or(0) + 1;
                n.insert(j, k);
                if k > bs {
                    (bi, bj, bs) = (i + 1 - k, j + 1 - k, k);
                }
            }
            j2 = n;
        }
        while bi > alo && bj > blo && self.a[bi - 1] == self.b[bj - 1] {
            (bi, bj, bs) = (bi - 1, bj - 1, bs + 1);
        }
        while bi + bs < ahi && bj + bs < bhi && self.a[bi + bs] == self.b[bj + bs] {
            bs += 1;
        }
        (bi, bj, bs)
    }

    fn bloques(&self) -> Vec<(usize, usize, usize)> {
        let mut q = vec![(0, self.a.len(), 0, self.b.len())];
        let mut m = vec![];
        while let Some((alo, ahi, blo, bhi)) = q.pop() {
            let (i, j, k) = self.largo(alo, ahi, blo, bhi);
            if k > 0 {
                m.push((i, j, k));
                if alo < i && blo < j {
                    q.push((alo, i, blo, j));
                }
                if i + k < ahi && j + k < bhi {
                    q.push((i + k, ahi, j + k, bhi));
                }
            }
        }
        m.sort();
        let mut o: Vec<(usize, usize, usize)> = vec![];
        for (i, j, k) in m {
            match o.last_mut() {
                Some(u) if u.0 + u.2 == i && u.1 + u.2 == j => u.2 += k,
                _ => o.push((i, j, k)),
            }
        }
        o.push((self.a.len(), self.b.len(), 0));
        o
    }

    pub fn iguales(&self) -> usize {
        self.bloques().iter().map(|b| b.2).sum()
    }

    pub fn ratio(&self) -> f64 {
        let n = self.a.len() + self.b.len();
        if n == 0 { 1.0 } else { 2.0 * self.iguales() as f64 / n as f64 }
    }

    /// (operación, a desde, a hasta, b desde, b hasta)
    pub fn ops(&self) -> Vec<(Op, usize, usize, usize, usize)> {
        let (mut i, mut j, mut o) = (0, 0, vec![]);
        for (ai, bj, n) in self.bloques() {
            let op = match (i < ai, j < bj) {
                (true, true) => Some(Op::Cambia),
                (true, false) => Some(Op::Quita),
                (false, true) => Some(Op::Pone),
                _ => None,
            };
            o.extend(op.map(|op| (op, i, ai, j, bj)));
            (i, j) = (ai + n, bj + n);
            if n > 0 {
                o.push((Op::Igual, ai, i, bj, j));
            }
        }
        o
    }
}

pub fn ratio(a: &str, b: &str) -> f64 {
    let (a, b): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    Dif::new(&a, &b, true).ratio()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn como_difflib() {
        assert!((ratio("abcd", "bcde") - 0.75).abs() < 1e-9);
        assert_eq!(ratio("", ""), 1.0);
        let (a, b) = (["qab", "x", "c"], ["qab", "y", "z", "c"]);
        assert_eq!(Dif::new(&a, &b, false).ops(), [(Op::Igual, 0, 1, 0, 1), (Op::Cambia, 1, 2, 1, 3), (Op::Igual, 2, 3, 3, 4)]);
    }
}
