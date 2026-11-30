# Execução de SPEC CPU 2017

O runner abaixo substitui o esboço genérico para o recorte de três programas
definido para o TP2: `mcf`, `gcc` e `perlbench`. Ele não inclui SPEC, binaries,
inputs nem dados licenciados. O grupo precisa ter acesso autorizado ao pacote e
preparar os comandos e arquivos de entrada corretos para a instalação local.

## Preparação

1. Prepare um checkout limpo do gem5 v24.1.0.3 e aplique o overlay do projeto,
   conforme `tp2/gem5/README.md`.
2. Compile `gem5.opt` para X86 e confirme que ele foi compilado após a aplicação
   do overlay.
3. Crie uma cópia local de `workloads.example.json`. Preencha os caminhos e
   argumentos aceitos pela instalação autorizada do SPEC. Caminhos de
   `executable` e `cwd` relativos são resolvidos a partir da pasta do manifesto;
   caminhos em `inputs` são relativos ao `cwd`.
4. Liste em `inputs` todos os arquivos necessários no diretório de execução.
   O runner copia esses arquivos para cada repetição/política, evitando que
   saídas de uma execução contaminem a outra. Apenas arquivos individuais
   dentro do `cwd` são aceitos; dados maiores exigem espaço adicional para as
   seis cópias por workload. Faça os argumentos do benchmark referirem esses
   arquivos por caminhos relativos ao `cwd`, para que usem a cópia isolada.

O exemplo é um modelo, não um conjunto válido de parâmetros SPEC. Não o execute
sem substituir os placeholders por comandos e inputs reais e autorizados.

## Execução

Em Linux/WSL, a partir da raiz do repositório:

```sh
python3 tp2/gem5/run_tp2_spec.py \
  --gem5-root /caminho/para/gem5 \
  --gem5-bin /caminho/para/gem5/build/X86/gem5.opt \
  --manifest /caminho/para/workloads.json \
  --output-dir /caminho/para/resultados-spec \
  --repetitions 3 \
  --warmup-insts 100000 \
  --roi-insts 300000
```

O gem5 precisa estar exatamente no commit da tag v24.1.0.3, com o overlay
Treasure-LRU aplicado; o runner verifica isso antes de iniciar. Cada workload
usa um único X86 O3CPU, L1I de 32 KiB, L1D de 64 KiB e L2 compartilhada de 2 MiB
/ 16 vias por padrão. O processador executa em O3 desde o início: o aquecimento
e a ROI são separados por contagens de instruções commitadas, e as estatísticas
são reiniciadas no limite da ROI.

O runner executa LRU e Treasure-LRU em pares para cada repetição e preserva
`stats.txt`, `roi.json`, logs, hashes do executável e inputs, manifesto usado e
relatórios agregados em `analysis/`. O `runs.json` só é atualizado depois de
cada execução aceita. Um erro interrompe o experimento; resultados parciais
ficam no diretório de saída e não devem ser tratados como uma matriz completa.

## Limitações de interpretação

O overlay atual é instrumentação: não implementa entrega de dados pelo buffer,
coerência ou latência de uma defesa funcional. A execução SPEC pode comparar
contadores e desempenho da instrumentação, mas não demonstra mitigação de
ataques, segurança entre processos ou overhead de uma defesa completa. A
configuração de ROI fixa também não substitui a validação de correção de cada
comando, entrada e fase representativa.
