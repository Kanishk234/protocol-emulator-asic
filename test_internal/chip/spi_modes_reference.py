"""SPI edge oracle from CPOL/CPHA definitions, independent of TRIPWIRE internals.

CPOL selects the idle clock level. CPHA=0 samples on the first/leading edge;
CPHA=1 samples on the second/trailing edge. Data changes on the other edge.
Words are MSB first; each reply after the first echoes the preceding word.
"""


def recipe(mode,bits,period):
    if mode not in range(4) or bits not in [8,16]:
        raise ValueError('Unsupported test recipe')
    idle,phase=mode>>1,mode&1
    sample_rise=idle==phase
    return dict(PERIOD=period,WORD_BITS=bits,SCK_IDLE=idle,
        TX_EDGE='fall' if sample_rise else 'rise',
        RX_EDGE='rise' if sample_rise else 'fall',PRELOAD=1-phase)


class ModeTarget:
    def __init__(self,mode,bits,first):
        self.idle,self.phase=mode>>1,mode&1
        self.width=bits;self.first=first
        self.received=[];self.miso=1;self.previous=(self.idle,1)
        self.count=0;self.in_word=0;self.out_word=first;self.next_word=first

    def step(self,sck,mosi,cs):
        previous=self.previous;self.previous=(sck,cs)
        if cs:
            self.miso=1
        elif previous[1]:
            self.count=0;self.in_word=0;self.out_word=self.next_word=self.first
            self.miso=(self.first>>(self.width-1)&1) if self.phase==0 else 1
        elif sck!=previous[0]:
            leading=sck!=self.idle
            sample=leading if self.phase==0 else not leading
            if sample:
                self.in_word=(self.in_word<<1)|mosi
                self.count+=1
                if self.count==self.width:
                    self.received.append(self.in_word)
                    self.next_word=self.in_word
                    self.in_word=0;self.count=0
            else:
                if self.count==0:self.out_word=self.next_word
                self.miso=self.out_word>>(self.width-1-self.count)&1
        return self.miso
